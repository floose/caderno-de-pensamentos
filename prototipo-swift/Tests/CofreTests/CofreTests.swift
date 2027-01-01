@testable import Cofre
import Foundation
import Testing

private let fixtures = URL(filePath: #filePath).deletingLastPathComponent().appending(path: "../../../tests/fixtures").standardizedFileURL
private let date = "2026-01-02T03:04:05Z"

private func entry(_ id: String = "n", attachments: [String] = [], tags: [String] = [], created: String = date) -> Entry {
    Entry(id: id, title: "Título", body: "Corpo", collectionID: "c", tags: tags, createdAt: created, updatedAt: date,
          publishedAt: nil, favorite: false, attachments: attachments)
}

private func snapshot(_ entries: [Entry] = [entry()]) -> Snapshot {
    Snapshot(document: Document(collections: [NoteCollection(id: "c", name: "Geral")], entries: entries))
}

private func withFolder(_ body: (URL) throws -> Void) throws {
    let path = realpath(NSTemporaryDirectory(), nil)!
    defer { free(path) }
    let folder = URL(filePath: String(cString: path)).appending(path: "cofre-\(UUID().uuidString)")
    try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: false, attributes: [.posixPermissions: 0o700])
    defer { try? FileManager.default.removeItem(at: folder) }
    try body(folder)
}

@Suite struct VaultTests {
    @Test func opensReferenceVaultAndRejectsWrongPassword() throws {
        try withFolder { folder in
            let file = folder.appending(path: "referencia.cpv")
            try FileManager.default.copyItem(at: fixtures.appending(path: "cofre_referencia.cpv"), to: file)
            #expect(throws: VaultError.authentication) { try VaultSession.open(file, password: "senha errada") }
            let session = try VaultSession.open(file, password: "sênha de referência".decomposedStringWithCanonicalMapping)
            #expect(try session.snapshot.attachments.first?.data == Data(contentsOf: fixtures.appending(path: "pixel.png")))
            session.close()
            #expect(throws: VaultError.sessionClosed) { try session.snapshot }
        }
    }

    @Test func refusesToOverwriteExternalChange() throws {
        try withFolder { folder in
            let file = folder.appending(path: "base.cpv")
            let first = try VaultSession.create(at: file, password: "senha", snapshot: snapshot())
            #expect(throws: VaultError.fileExists) { try VaultSession.create(at: file, password: "senha", snapshot: snapshot()) }
            let second = try VaultSession.open(file, password: "senha")
            try second.save(snapshot([entry("outra")]))
            #expect(throws: VaultError.concurrentModification) { try first.save(snapshot()) }
            #expect(try VaultSession.open(file, password: "senha").snapshot.document.entries.map(\.id) == ["outra"])
        }
    }

    @Test func failedSaveKeepsFileAndLeavesNoTemporary() throws {
        try withFolder { folder in
            let file = folder.appending(path: "base.cpv")
            let session = try VaultSession.create(at: file, password: "senha", snapshot: snapshot())
            let before = try Data(contentsOf: file)
            let large = snapshot([entry(tags: (0..<100_001).map { "t\($0)" })])
            #expect(throws: VaultError.capacityExceeded(.items, actualBytes: nil, limitBytes: nil)) { try session.save(large) }
            #expect(try Data(contentsOf: file) == before)
            #expect(try session.snapshot.document.entries[0].tags.isEmpty)
            #expect(try FileManager.default.contentsOfDirectory(atPath: folder.path).count == 1)
            let mode = try FileManager.default.attributesOfItem(atPath: file.path)[.posixPermissions] as? Int
            #expect(mode == 0o600)
        }
    }

    @Test func passwordChangeRequiresCurrentPasswordAndKeepsOldBackup() throws {
        try withFolder { folder in
            let file = folder.appending(path: "base.cpv"), backup = folder.appending(path: "copia.cpv")
            let session = try VaultSession.create(at: file, password: "antiga", snapshot: snapshot())
            try session.exportBackup(to: backup)
            #expect(throws: VaultError.authentication) { try session.changePassword(from: "errada", to: "nova") }
            #expect(throws: VaultError.invalidPassword) { try session.changePassword(from: "antiga", to: "") }
            try session.changePassword(from: "antiga", to: "nova")
            try session.save(snapshot([entry("depois")]))
            #expect(throws: VaultError.authentication) { try VaultSession.open(file, password: "antiga") }
            #expect(try VaultSession.open(file, password: "nova").snapshot.document.entries[0].id == "depois")
            #expect(try VaultSession.open(backup, password: "antiga").snapshot.document.entries[0].id == "n")
        }
    }

    @Test func rejectsSymbolicLinksAndSharedFolders() throws {
        try withFolder { folder in
            let file = folder.appending(path: "base.cpv"), link = folder.appending(path: "link.cpv")
            try VaultSession.create(at: file, password: "senha", snapshot: snapshot()).close()
            try FileManager.default.createSymbolicLink(at: link, withDestinationURL: file)
            #expect(throws: VaultError.self) { try VaultSession.open(link, password: "senha") }
            try FileManager.default.setAttributes([.posixPermissions: 0o777], ofItemAtPath: folder.path)
            #expect(throws: VaultError.self) { try VaultSession.open(file, password: "senha") }
        }
    }
}

@Suite struct SchemaTests {
    @Test(arguments: ["2026-01-02T03:04:05Z", "2026-01-02T03:04:05.123456+00:00", "2026-01-02 03:04Z", "2024-02-29T00:00:00+0000"])
    func acceptsUTCDates(_ text: String) { #expect(UTCDate.parse(text) != nil) }

    @Test(arguments: ["2026-01-02", "2026-01-02T03:04:05", "2026-01-02T03:04:05-03:00", "2026-02-30T00:00:00Z", "ontem"])
    func rejectsOtherDates(_ text: String) {
        #expect(UTCDate.parse(text) == nil)
        #expect(throws: VaultError.self) { try Codec.prepare(snapshot([entry(created: text)])) }
    }

    /// O atalho das datas só pode aceitar o que o método geral aceita, com o mesmo instante.
    @Test func quickDatesMatchTheGeneralMethod() {
        var quick = 0
        func compare(_ text: String) {
            guard let date = UTCDate.parseCommon(text) else { return }
            quick += 1
            #expect(date == UTCDate.parseGeneral(text), "\(text)")
        }
        for year in [0, 1582, 1583, 1900, 1970, 2000, 2024, 2026, 2100, 9999] {
            for month in 0...13 {
                for day in [0, 1, 28, 29, 30, 31, 32] {
                    compare(String(format: "%04d-%02d-%02dT23:59:58Z", year, month, day))
                }
            }
        }
        for text in ["2026-01-02T24:00:00Z", "2026-01-02T00:60:00Z", "2026-01-02T00:00:60Z", "2026-01-02T03:04:05+00:00",
                     "2026-01-02T03:04:05+01:00", "2026-01-02T03:04:05", "２026-01-02T03:04:05Z", ""] { compare(text) }
        #expect(quick > 400)
        #expect(UTCDate.parseCommon("2026-01-02T03:04:05+01:00") == nil && UTCDate.parseCommon("2100-02-29T00:00:00Z") == nil)
    }

    @Test func rejectsBrokenReferences() {
        #expect(throws: VaultError.self) { try Codec.prepare(snapshot([entry(), entry()])) }
        #expect(throws: VaultError.self) { try Codec.prepare(snapshot([entry(attachments: ["solto"])])) }
        #expect(throws: VaultError.self) { try Codec.prepare(snapshot([entry("c")])) }
        #expect(throws: VaultError.self) { try Codec.prepare(snapshot([entry(tags: ["a", "a"])])) }
    }

    /// O app em Python distingue grafias Unicode equivalentes; recusá-las fecharia cofres válidos.
    @Test func distinguishesUnicodeSpellings() throws { _ = try Codec.prepare(snapshot([entry(tags: ["é", "e\u{301}"])])) }

    @Test(arguments: [
        #"{"a":1,"a":2}"#, #"{"a":1,}"#, "[01]", #"["\x"]"#, #"["\ud800"]"#, "[1] 2", "\"\u{1}\"", "", "[",
        String(repeating: "[", count: 200),
    ])
    func rejectsInvalidJSON(_ text: String) {
        #expect(throws: VaultError.self) {
            try Array(text.utf8).withUnsafeBufferPointer { _ = try JSONReader.parse($0, maximumValues: 1000) }
        }
    }

    @Test func readsEscapes() throws {
        let value = try Array(#""\u00e9\ud83d\ude00\n\/""#.utf8).withUnsafeBufferPointer { try JSONReader.parse($0, maximumValues: 1) }
        guard case .string(let text) = value else { Issue.record("texto esperado"); return }
        #expect(text == "é😀\n/")
    }
}
