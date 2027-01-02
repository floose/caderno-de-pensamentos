import Cofre
import Foundation

/// Fluxos da base: criar, abrir, fechar, backup e senha.
extension Notebook {
    private static let folderWarning = "Arquivo fora da pasta de teste"

    func alert(_ title: String, _ message: String) async { await dialogs?.alert(title, message) }

    /// Roda a derivação da senha fora da tela principal, que continua respondendo.
    private func offMain<Value: Sendable>(_ activity: String, _ work: @escaping @Sendable () throws -> Value) async -> Result<Value, any Error> {
        self.activity = activity
        defer { self.activity = nil }
        return await Task.detached(priority: .userInitiated) { Result { try work() } }.value
    }

    public func createVault() async {
        guard let dialogs, let target = await chooseFile(.save, "Criar base", name: "Meu caderno") else { return }
        guard !FileManager.default.fileExists(atPath: target.path(percentEncoded: false)) else {
            return await alert("Não foi possível criar", "Já existe uma base com esse nome nesta pasta.")
        }
        guard let password = await dialogs.password("Criar base", "Escolha uma senha para esta base.", action: "Continuar"),
              let confirmation = await dialogs.password("Confirmar senha", "Digite a senha novamente para confirmar.", action: "Confirmar") else { return }
        guard !password.isEmpty, password.unicodeScalars.elementsEqual(confirmation.unicodeScalars) else {
            return await alert("Não foi possível criar", "A senha está vazia ou as confirmações não coincidem.")
        }
        guard await resolveDraft() else { return }
        let snapshot = Snapshot(document: Document(collections: [NoteCollection(id: "default", name: "Geral")]))
        switch await offMain("Criando a base…", { try VaultSession.create(at: target, password: password, snapshot: snapshot) }) {
        case .success(let session): await activateAndRemember(session)
        case .failure(VaultError.fileExists):
            await alert("Não foi possível criar", "Já existe uma base com esse nome nesta pasta.")
        case .failure(VaultError.durabilityUncertain):
            await alert("Gravação incerta", "O arquivo pode ter sido criado, mas não foi possível confirmar sua gravação. "
                + "Não tente sobrescrevê-lo; escolha-o e tente abri-lo para validar.")
        case .failure:
            await alert("Não foi possível criar", "Verifique o local escolhido e tente novamente.")
        }
    }

    public func chooseVault() async {
        guard let target = await chooseFile(.open, "Escolher base") else { return }
        await unlock(target)
    }

    /// Abre um cofre; a mensagem de falha não revela o motivo interno.
    func unlock(_ url: URL) async {
        guard environment.allowsInTestProfile(url) else {
            return await alert(Self.folderWarning, "No perfil de teste, escolha um arquivo dentro da pasta de teste indicada no Terminal.")
        }
        guard !openVaults.isOpenElsewhere(url, than: self) else { return await alertOpenElsewhere(url) }
        guard session?.url.path(percentEncoded: false) != url.path(percentEncoded: false),
              let password = await dialogs?.password("Abrir base", "Digite a senha de \(url.lastPathComponent) para desbloqueá-la.", action: "Abrir base")
        else { return }
        guard case .success(let session) = await offMain("Abrindo a base…", { try VaultSession.open(url, password: password) }) else {
            return await alert("Não foi possível abrir a base",
                               "A senha pode estar incorreta ou o arquivo pode estar inválido ou indisponível.")
        }
        await activateAndRemember(session)
    }

    private func alertOpenElsewhere(_ url: URL) async {
        await alert("Esta base já está aberta", "\(url.lastPathComponent) está aberta em outra janela do Caderno. "
            + "Use aquela janela ou escolha outra base.")
    }

    /// Troca de base. O rascunho é conferido aqui, pois pode ter mudado durante a preparação.
    private func activateAndRemember(_ session: VaultSession) async {
        guard await resolveDraft() else { return session.close() }
        // Outra janela pode ter aberto a mesma base enquanto esta pedia a senha.
        guard !openVaults.isOpenElsewhere(session.url, than: self) else {
            session.close()
            return await alertOpenElsewhere(session.url)
        }
        do { try activate(session) } catch {
            return await alert("Não foi possível abrir a base", "Feche o aplicativo e tente novamente.")
        }
        do { try preferences.save(lastVault: session.url) } catch {
            await alert("Base aberta", "A base está aberta, mas não foi possível lembrar este caminho.")
        }
    }

    /// Oferece a última base usada, com a permissão guardada pelo sistema.
    public func restoreLastVault() async {
        guard let url = preferences.lastVault(), environment.allowsInTestProfile(url) else { return }
        guard FileManager.default.fileExists(atPath: url.path(percentEncoded: false)) else {
            return await alert("Base não localizada", "A última base usada não foi encontrada. Escolha uma base ou crie outra.")
        }
        await unlock(url)
    }

    /// Fecha a base depois de resolver o rascunho; falso se o usuário cancelar.
    @discardableResult public func closeVault() async -> Bool {
        guard await resolveDraft() else { return false }
        release()
        return true
    }

    public func exportBackup() async {
        guard let session, await resolveDraft(),
              let target = await chooseFile(.save, "Exportar backup criptografado", name: backupName(session.url)) else { return }
        do {
            try session.exportBackup(to: target)
            await alert("Backup exportado", "A cópia criptografada foi criada em \(target.path(percentEncoded: false)).")
        } catch VaultError.durabilityUncertain {
            await alert("Cópia com gravação incerta", "O arquivo pode estar visível em \(target.path(percentEncoded: false)). "
                + "Confira-o abrindo a cópia antes de confiar nela.")
        } catch {
            await alert("Não foi possível exportar o backup", "A base pode ter mudado, o destino pode existir ou o local pode "
                + "estar indisponível. Nenhum arquivo foi sobrescrito.")
        }
    }

    private func backupName(_ vault: URL) -> String {
        "\(vault.deletingPathExtension().lastPathComponent) – backup \(Date().formatted(.iso8601.year().month().day()))"
    }

    /// Valida um backup, copia para um arquivo novo e passa a usar essa cópia.
    public func restoreBackup() async {
        guard let dialogs, isOpen, await resolveDraft(),
              let backup = await chooseFile(.open, "Escolher backup para restaurar"),
              let target = await chooseFile(.save, "Restaurar como nova base", name: "Base restaurada") else { return }
        let path = target.path(percentEncoded: false)
        guard await dialogs.confirm("Restaurar como nova base", "A base atual continuará no arquivo original. Será criada uma cópia "
            + "em \(path), e o Caderno passará a usar essa cópia. Nenhum arquivo será sobrescrito.",
            action: "Restaurar cópia", cancelByDefault: false),
            let password = await dialogs.password("Senha do backup", "Digite a senha que protege esta cópia. Ela pode ser "
                + "diferente da senha da base atual.", action: "Restaurar cópia") else { return }
        switch await offMain("Restaurando a cópia…", { try VaultSession.restore(backup: backup, to: target, password: password) }) {
        case .success(let restored): await activateAndRemember(restored)
        case .failure(VaultError.durabilityUncertain):
            await alert("Restauração com gravação incerta", "O arquivo pode estar visível em \(path). A base atual continua aberta; "
                + "tente abrir a cópia para validá-la.")
        case .failure:
            await alert("Não foi possível restaurar o backup", "A senha pode estar incorreta ou a cópia pode estar inválida, "
                + "alterada ou indisponível. A base atual continua aberta.")
        }
    }

    public func changePassword() async {
        guard let dialogs, let session, await resolveDraft() else { return }
        guard await dialogs.changePassword({ await self.tryPasswordChange(session, $0, $1) }) else { return }
        await alert("Senha alterada", "Use a nova senha na próxima vez que abrir esta base. Exporte um backup novo: "
            + "os anteriores continuam com a senha antiga.")
    }

    /// Devolve nil se a nova senha já vale ou o motivo da recusa.
    private func tryPasswordChange(_ session: VaultSession, _ current: String, _ new: String) async -> String? {
        switch await offMain("Alterando a senha…", { try session.changePassword(from: current, to: new) }) {
        case .success: return nil
        case .failure(VaultError.authentication): return "A senha atual está incorreta. Nada foi alterado."
        case .failure(VaultError.invalidPassword): return "A nova senha é longa demais ou inválida. Nada foi alterado."
        case .failure(VaultError.durabilityUncertain):
            await alert("Senha alterada com gravação incerta", "A nova senha já vale, mas o macOS não confirmou a gravação no disco. "
                + "Mantenha a base aberta e exporte um backup agora.")
            return nil
        case .failure:
            return "Não foi possível concluir a troca. A senha anterior continua valendo; se ela não abrir a base, use a nova."
        }
    }

    /// Mostra o seletor do sistema e confere o perfil de teste.
    func chooseFile(_ mode: FileRequest.Mode, _ title: String, kind: FileRequest.Kind = .vault, name: String = "") async -> URL? {
        let folder = environment.testProfile ?? session?.url.deletingLastPathComponent() ?? environment.initialFolder
        let request = FileRequest(mode: mode, kind: kind, title: title, folder: folder, name: name)
        guard let url = await dialogs?.file(request) else { return nil }
        guard environment.allowsInTestProfile(url) else {
            await alert(Self.folderWarning, "Use somente arquivos dentro do perfil sintético indicado no Terminal.")
            return nil
        }
        return url
    }
}
