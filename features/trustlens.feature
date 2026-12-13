Feature: Review triage
  Scenario: Critical incident routing
    Given the TrustLens app is running
    When I submit the review "Checkout service crash and severe latency error on payment API!"
    Then the priority is "P1"

  Scenario: XSS attack is neutralized
    Given the TrustLens app is running
    When I submit the review "<script>alert('hacked')</script> Terrible bug in login!"
    Then the priority is "P2"
    And the security status is "THREAT NEUTRALIZED"
