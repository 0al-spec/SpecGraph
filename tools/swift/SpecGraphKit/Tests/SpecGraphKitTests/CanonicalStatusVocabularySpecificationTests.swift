@testable import SpecGraphKit
import XCTest

final class CanonicalStatusVocabularySpecificationTests: XCTestCase {
    func testRecognizesAllCanonicalStatusNames() {
        let specification = CanonicalStatusVocabularySpecification()
        for candidate in ["idea", "stub", "outlined", "specified", "linked", "reviewed", "frozen"] {
            XCTAssertTrue(specification.isSatisfiedBy(candidate), "Expected to recognize \(candidate)")
        }
    }

    func testRejectsDraftAndRequiresAnExactStatusName() {
        let specification = CanonicalStatusVocabularySpecification()
        for candidate in ["draft", "LINKED", " linked ", ""] {
            XCTAssertFalse(specification.isSatisfiedBy(candidate), "Expected to reject \(candidate.debugDescription)")
        }
    }
}
