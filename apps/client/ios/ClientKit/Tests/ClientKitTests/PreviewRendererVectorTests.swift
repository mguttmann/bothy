// SPDX-License-Identifier: Apache-2.0
//
// The title and body rules of a notification, held equal in Swift, Kotlin and Dart by the shared
// vector Fixtures/preview_vector.json (finding client-native-7; 01 10.2, D-M5-04-4).

import Foundation
import Testing

@testable import ClientKit

private struct PreviewVector: Decodable {
    struct Case: Decodable {
        let name: String
        let channel: String?
        let thread: String?
        let sender: String?
        let excerpt: String?
        let title: String
        let body: String
    }

    let placeholder_title: String
    let placeholder_body: String
    let cases: [Case]
}

@Test func testPreviewRulesMatchTheSharedVector() throws {
    let file = URL(fileURLWithPath: #filePath).deletingLastPathComponent().appendingPathComponent("Fixtures/preview_vector.json")
    let vector = try JSONDecoder().decode(PreviewVector.self, from: Data(contentsOf: file))
    let strings = PushStrings(notAvailable: "Message not available", titleFormat: "%1$@ · %2$@", textFormat: "%1$@: %2$@")
    #expect(!vector.cases.isEmpty)
    for item in vector.cases {
        var members: [String: Any] = ["kind": "message", "badge": 1]
        members["channel_name"] = item.channel
        members["thread_title"] = item.thread
        members["sender_display_name"] = item.sender
        members["excerpt"] = item.excerpt
        let preview = try #require(PushPreview.decode(JSONSerialization.data(withJSONObject: members)), "\(item.name)")
        let shown = PreviewRenderer.render(
            preview, placeholderTitle: vector.placeholder_title, placeholderBody: vector.placeholder_body, strings: strings)
        #expect(shown.title == item.title, "\(item.name)")
        #expect(shown.body == item.body, "\(item.name)")
    }
}
