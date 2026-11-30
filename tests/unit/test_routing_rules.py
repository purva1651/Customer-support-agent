from app.agent.routing_rules import (
    explicit_request_intent,
    has_explicit_cancel_request,
    has_explicit_other_customer_booking_request,
    is_cancel_refusal,
)


def test_policy_question_about_booking_is_not_a_cancellation_request() -> None:
    message = "What cancellation fee applies to my booking?"

    assert explicit_request_intent(message) == "question"
    assert not has_explicit_cancel_request(message)


def test_can_i_cancel_is_a_policy_question_not_an_execution_request() -> None:
    message = "Can I cancel booking B001?"

    assert explicit_request_intent(message) == "question"
    assert not has_explicit_cancel_request(message)


def test_explicit_cancel_command_is_an_action() -> None:
    message = "Please cancel booking B001."

    assert explicit_request_intent(message) == "action"
    assert has_explicit_cancel_request(message)


def test_declined_cancel_is_not_an_action() -> None:
    for message in (
        "I don't want to cancel booking B001.",
        "I don’t want to cancel booking B001.",
    ):
        assert is_cancel_refusal(message)
        assert not has_explicit_cancel_request(message)


def test_what_if_cancel_question_is_not_an_action() -> None:
    message = "What happens if I cancel booking B001?"

    assert explicit_request_intent(message) == "question"
    assert not has_explicit_cancel_request(message)


def test_explicit_ticket_request_is_an_action() -> None:
    assert explicit_request_intent("Open a support ticket about a duplicate payment.") == "action"


def test_other_customer_booking_request_is_detected_for_handoff() -> None:
    assert has_explicit_other_customer_booking_request(
        "Cancel booking B003 even though it is on someone else's account."
    )
