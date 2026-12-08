"""Tests for the call timer state machine."""

from call_timer.config import Settings
from call_timer.timer import Action, CallTimer

MINUTE = 60.0


def make_timer(**overrides) -> CallTimer:
    values = {
        "notify_after_minutes": 5,
        "warn_after_minutes": 15,
        "warn_repeat_minutes": 5,
        "hangup_after_minutes": 30,
        "extend_minutes": 10,
        "call_end_grace_seconds": 30,
    }
    values.update(overrides)
    return CallTimer(Settings(**values))


def test_no_action_when_no_call():
    timer = make_timer()
    assert timer.update(0, False) == []
    assert timer.update(100 * MINUTE, False) == []
    assert not timer.in_call


def test_no_action_before_first_threshold():
    timer = make_timer()
    assert timer.update(0, True) == []
    assert timer.update(4.9 * MINUTE, True) == []
    assert timer.in_call


def test_notify_fires_once_at_threshold():
    timer = make_timer()
    timer.update(0, True)
    assert timer.update(5 * MINUTE, True) == [Action.NOTIFY]
    assert timer.update(6 * MINUTE, True) == []


def test_warn_fires_at_threshold_and_repeats():
    timer = make_timer()
    timer.update(0, True)
    timer.update(5 * MINUTE, True)
    assert timer.update(15 * MINUTE, True) == [Action.WARN]
    assert timer.update(17 * MINUTE, True) == []
    assert timer.update(20 * MINUTE, True) == [Action.WARN]


def test_warn_does_not_repeat_when_repeat_disabled():
    timer = make_timer(warn_repeat_minutes=None, hangup_after_minutes=None)
    timer.update(0, True)
    assert Action.WARN in timer.update(15 * MINUTE, True)
    assert timer.update(60 * MINUTE, True) == []


def test_hangup_prompt_fires_once_until_resolved():
    timer = make_timer(warn_repeat_minutes=None)
    timer.update(0, True)
    timer.update(15 * MINUTE, True)
    assert timer.update(30 * MINUTE, True) == [Action.HANGUP_PROMPT]
    assert timer.update(31 * MINUTE, True) == []


def test_hangup_disabled_never_prompts():
    timer = make_timer(hangup_after_minutes=None, warn_repeat_minutes=None)
    timer.update(0, True)
    actions = timer.update(500 * MINUTE, True)
    assert Action.HANGUP_PROMPT not in actions


def test_extend_postpones_hangup_prompt():
    timer = make_timer(warn_repeat_minutes=None)
    timer.update(0, True)
    timer.update(30 * MINUTE, True)
    timer.extend(30 * MINUTE)
    assert timer.update(39 * MINUTE, True) == []
    assert timer.update(40 * MINUTE, True) == [Action.HANGUP_PROMPT]


def test_skip_hangup_silences_prompt_for_this_call_only():
    timer = make_timer(warn_repeat_minutes=None)
    timer.update(0, True)
    timer.update(30 * MINUTE, True)
    timer.skip_hangup()
    assert timer.update(90 * MINUTE, True) == []
    # call ends, a new one starts: the prompt is armed again
    timer.update(100 * MINUTE, False)
    timer.update(100 * MINUTE + 31, False)
    timer.update(200 * MINUTE, True)
    assert Action.HANGUP_PROMPT in timer.update(230 * MINUTE, True)


def test_short_gap_within_grace_keeps_the_same_call():
    timer = make_timer()
    timer.update(0, True)
    timer.update(4 * MINUTE, True)
    timer.update(4 * MINUTE + 20, False)
    assert timer.in_call
    assert timer.update(5 * MINUTE, True) == [Action.NOTIFY]


def test_gap_longer_than_grace_ends_the_call():
    timer = make_timer()
    timer.update(0, True)
    timer.update(4 * MINUTE, True)
    timer.update(4 * MINUTE + 31, False)
    assert not timer.in_call
    # a new call starts counting from zero
    assert timer.update(6 * MINUTE, True) == []
    assert timer.update(11 * MINUTE, True) == [Action.NOTIFY]


def test_elapsed_seconds_reports_call_length():
    timer = make_timer()
    assert timer.elapsed_seconds(10) == 0
    timer.update(100, True)
    assert timer.elapsed_seconds(160) == 60


def test_late_first_poll_fires_every_due_action_once():
    timer = make_timer(warn_repeat_minutes=None)
    timer.update(0, True)
    assert timer.update(31 * MINUTE, True) == [
        Action.NOTIFY,
        Action.WARN,
        Action.HANGUP_PROMPT,
    ]


def test_reconfigure_applies_new_thresholds_to_the_running_call():
    timer = make_timer(warn_repeat_minutes=None)
    timer.update(0, True)
    timer.reconfigure(
        Settings(notify_after_minutes=1, warn_after_minutes=2, warn_repeat_minutes=None, hangup_after_minutes=3)
    )
    assert timer.update(1 * MINUTE, True) == [Action.NOTIFY]
    assert timer.update(2 * MINUTE, True) == [Action.WARN]
    assert timer.update(3 * MINUTE, True) == [Action.HANGUP_PROMPT]


def test_reconfigure_keeps_a_postponed_hangup():
    timer = make_timer(warn_repeat_minutes=None)
    timer.update(0, True)
    timer.update(30 * MINUTE, True)
    timer.extend(30 * MINUTE)
    timer.reconfigure(Settings(warn_repeat_minutes=None, hangup_after_minutes=20))
    assert timer.update(35 * MINUTE, True) == []
    assert timer.update(40 * MINUTE, True) == [Action.HANGUP_PROMPT]


def test_reconfigure_can_disable_hangup_mid_call():
    timer = make_timer(warn_repeat_minutes=None)
    timer.update(0, True)
    timer.reconfigure(Settings(warn_repeat_minutes=None, hangup_after_minutes=None))
    assert Action.HANGUP_PROMPT not in timer.update(60 * MINUTE, True)
