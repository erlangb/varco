"""The time rule (plugin/scripts/timing.py) on small registers written here, and — when one is given — on a real one.

    python3 -m unittest discover tests
    VARCO_TEST_REGISTER=/path/to/.varco/sessions.jsonl python3 -m unittest discover tests

The reference register is not in this repository: without the variable those tests are skipped.
"""
import datetime, os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'plugin', 'scripts'))
import timing as T

T0 = datetime.datetime(2026, 1, 5, 9, 0, tzinfo=datetime.timezone.utc)
at = lambda minutes: T0 + datetime.timedelta(seconds=round(minutes * 60))
M = 60


def register(*rows):
    """rows: (minute, event, session[, agent_id or a dict of other fields]) → events as timing.load returns them.
    A subagent event gets an agent type unless the dict says otherwise."""
    out = []
    for minute, event, sid, *rest in rows:
        e = {'ts': at(minute).isoformat(), 't': at(minute), 'event': event, 'session_id': sid}
        if rest and isinstance(rest[0], dict):
            e.update(rest[0])
        elif rest:
            e.update(agent_id=rest[0], agent_type='varco:backend')
        out.append(e)
    return sorted(out, key=lambda e: e['t'])


def ask(a, b, sid, end='PostToolUse'):
    """A question to the person from minute a to minute b."""
    q = {'tool': 'AskUserQuestion', 'tool_use_id': f'q{a}'}
    return [(a, 'PreToolUse', sid, q), (b, end, sid, q)]


def answer(card, kind, minutes, start=None):
    e = {'ts': at(9999).isoformat(), 't': at(9999), 'event': 'Answer', 'card': card, 'kind': kind, 'minutes': minutes}
    if start is not None:
        e['start'] = at(start).isoformat()
    return e


def turn(a, b, sid):
    return [(a, 'UserPromptSubmit', sid), (b, 'Stop', sid)]


WHOLE = (at(0), at(100000))


class Stretches(unittest.TestCase):
    def test_turn_and_pause(self):
        sts, pauses = T.stretches(register(*turn(0, 2, 'a'), *turn(5, 6, 'a')))
        self.assertEqual([(s[0], s[1]) for s in sts], [(at(0), at(2)), (at(5), at(6))])
        self.assertEqual([(p[0], p[1]) for p in pauses], [(at(2), at(5))])

    def test_pause_under_three_seconds_is_ignored(self):
        _, pauses = T.stretches(register(*turn(0, 2, 'a'), *turn(2 + 2 / 60, 3, 'a')))
        self.assertEqual(pauses, [])

    def test_automatic_message_continues_the_stretch(self):
        # the turn stops, a background subagent ends 10 minutes later, the harness resumes 2 seconds after it
        evs = register(*turn(0, 2, 'a'), (12, 'SubagentStop', 'a', 'x'), *turn(12 + 2 / 60, 13, 'a'), *turn(20, 21, 'a'))
        sts, pauses = T.stretches(evs)
        self.assertEqual([(s[0], s[1]) for s in sts], [(at(0), at(13)), (at(20), at(21))])
        self.assertEqual([(p[0], p[1]) for p in pauses], [(at(13), at(20))])

    def test_automatic_message_whatever_the_row_order(self):
        # same second, the SubagentStop written after the message
        evs = register(*turn(0, 2, 'a'), (12, 'UserPromptSubmit', 'a'), (12, 'SubagentStop', 'a', 'x'), (13, 'Stop', 'a'))
        self.assertEqual(len(T.stretches(evs)[0]), 1)

    def test_subagent_stop_of_another_session_does_not_make_a_message_automatic(self):
        evs = register(*turn(0, 2, 'a'), (12, 'SubagentStop', 'b', 'x'), *turn(12, 13, 'a'))
        self.assertEqual(len(T.stretches(evs)[1]), 1)

    def test_an_agent_of_claude_codes_own_does_not_make_a_message_automatic(self):
        # a SubagentStop with an empty type follows every Stop: a message typed right after it is the person's
        evs = register(*turn(0, 2, 'a'), (2 + 1 / 60, 'SubagentStop', 'a', {'agent_id': 'x', 'agent_type': ''}), *turn(2 + 3 / 60, 3, 'a'))
        self.assertEqual(len(T.stretches(evs)[0]), 2)

    def test_the_recorded_tag_decides_and_the_clock_is_not_asked(self):
        # the report of a background subagent arrives 16 seconds after its SubagentStop, opening with a tag
        late = register(*turn(0, 2, 'a'), (12, 'SubagentStop', 'a', 'x'), (12.3, 'UserPromptSubmit', 'a', {'tag': 'task-notification'}), (13, 'Stop', 'a'))
        self.assertEqual([(s[0], s[1]) for s in T.stretches(late)[0]], [(at(0), at(13))])
        # a message with no tag is the person's, even in the same second as a SubagentStop; so is one that opens with a paste
        for tag in ('', 'pasted_content'):
            hand = register(*turn(0, 2, 'a'), (12, 'SubagentStop', 'a', 'x'), (12, 'UserPromptSubmit', 'a', {'tag': tag}), (13, 'Stop', 'a'))
            sts, pauses = T.stretches(hand)
            self.assertEqual((len(sts), [(p[0], p[1]) for p in pauses]), (2, [(at(2), at(12))]))

    def test_a_question_inside_a_turn_is_a_pause(self):
        evs = register((0, 'UserPromptSubmit', 'a'), *ask(4, 10, 'a'), (12, 'Stop', 'a'))
        sts, pauses = T.stretches(evs)
        self.assertEqual([(s[0], s[1]) for s in sts], [(at(0), at(4)), (at(10), at(12))])
        self.assertEqual([(p[0], p[1]) for p in pauses], [(at(4), at(10))])
        m = T.measure(evs, WHOLE, WHOLE)
        self.assertEqual((m['agent'], m['person_measured']), (6 * M, 12 * M))   # the agent waited six minutes: they are the person's only

    def test_a_question_left_waiting_is_asked_about_at_close(self):
        evs = register((0, 'UserPromptSubmit', 'a'), *ask(4, 49, 'a'), (50, 'Stop', 'a'))
        m = T.measure(evs, WHOLE, WHOLE)
        self.assertEqual(([(a, b) for a, b, _ in m['asked']], m['agent'], m['guard']), ([(at(4), at(49))], 5 * M, []))

    def test_a_question_answered_by_writing_over_it_or_refused_still_ends(self):
        for end in ('PostToolUseFailure', 'UserPromptSubmit'):
            evs = register((0, 'UserPromptSubmit', 'a'), *ask(4, 10, 'a', end), (12, 'Stop', 'a'))
            self.assertEqual([(p[0], p[1]) for p in T.stretches(evs)[1]], [(at(4), at(10))], end)

    def test_stretch_with_no_end_closes_at_the_last_event_of_its_session(self):
        evs = register(*turn(0, 2, 'a'), (5, 'UserPromptSubmit', 'a'), (9, 'SubagentStop', 'a', 'x'), *turn(500, 501, 'b'))
        last = [s for s in T.stretches(evs)[0] if s[2] == 'a'][-1]
        self.assertEqual((last[0], last[1], last[3]), (at(5), at(9), True))

    def test_the_caller_runs_to_now(self):
        evs = register(*turn(0, 2, 'a'), (5, 'UserPromptSubmit', 'a'))
        last = T.stretches(evs, now=at(8))[0][-1]
        self.assertEqual((last[1], last[3]), (at(8), False))


class Subagents(unittest.TestCase):
    def test_a_reused_id_pairs_in_order(self):
        evs = register((0, 'SubagentStart', 'a', 'x'), (3, 'SubagentStop', 'a', 'x'), (5, 'SubagentStart', 'a', 'x'), (9, 'SubagentStop', 'a', 'x'))
        self.assertEqual([(s[0], s[1]) for s in T.subagents(evs)], [(at(0), at(3)), (at(5), at(9))])

    def test_a_second_start_while_open_discards_both(self):
        evs = register((0, 'SubagentStart', 'a', 'x'), (2, 'SubagentStart', 'a', 'x'), (7, 'SubagentStop', 'a', 'x'),
                       (10, 'SubagentStart', 'a', 'y'), (11, 'SubagentStop', 'a', 'y'), (12, 'SubagentStop', 'a', 'z'))
        self.assertEqual([(s[0], s[1]) for s in T.subagents(evs)], [(at(10), at(11))])


class Measure(unittest.TestCase):
    def test_person_time_counts_a_minute_once_across_sessions(self):
        # two sessions, the same ten minutes: pauses and short stretches in both
        evs = register(*turn(0, 2, 'a'), *turn(6, 8, 'a'), *turn(1, 3, 'b'), *turn(7, 10, 'b'))
        m = T.measure(evs, WHOLE, WHOLE)
        self.assertEqual(m['person_measured'], 10 * M)
        self.assertEqual(m['agent'], 7 * M)          # 0–3 and 6–10: the agent's union, a count of its own
        self.assertEqual(m['asked'], [])

    def test_a_stretch_over_the_watch_threshold_is_not_the_persons_and_is_not_asked(self):
        evs = register(*turn(0, 2, 'a'), *turn(4, 16, 'a'), *turn(18, 19, 'a'))
        m = T.measure(evs, WHOLE, WHOLE)
        self.assertEqual(m['person_measured'], (2 + 2 + 2 + 1) * M)
        self.assertEqual(m['asked'], [])
        self.assertEqual(m['agent'], 15 * M)

    def test_a_long_pause_is_asked_and_stays_unassigned_without_an_answer(self):
        evs = register(*turn(0, 2, 'a'), *turn(49, 50, 'a'))
        m = T.measure(evs, WHOLE, WHOLE, card='F01')
        self.assertEqual([(a, b, got) for a, b, got in m['asked']], [(at(2), at(49), None)])
        self.assertEqual((m['person_declared'], m['person_unassigned']), (0, 47 * M))

    def test_an_answer_is_declared_time_and_zero_is_an_answer(self):
        evs = register(*turn(0, 2, 'a'), *turn(49, 50, 'a'), *turn(100, 101, 'a'))
        m = T.measure(evs + [answer('F01', 'pause', 15, 2), answer('F01', 'pause', 0, 50), answer('F01', 'other', 10)], WHOLE, WHOLE, card='F01')
        self.assertEqual([got for _, _, got in m['asked']], [15, 0])
        self.assertEqual((m['person_declared'], m['person_unassigned']), (25 * M, 0))

    def test_the_last_answer_for_a_stretch_wins_and_other_cards_are_ignored(self):
        evs = register(*turn(0, 2, 'a'), *turn(49, 50, 'a'))
        m = T.measure(evs + [answer('F01', 'pause', 15, 2), answer('F02', 'pause', 40, 2), answer('F01', 'pause', 5, 2)], WHOLE, WHOLE, card='F01')
        self.assertEqual(m['person_declared'], 5 * M)

    def test_the_part_of_a_long_pause_covered_by_another_session_is_not_asked(self):
        # session a is silent for 2h08; in session b the person works for the first hour of it
        b = [e for i in range(0, 60, 4) for e in turn(3 + i, 5 + i, 'b')]
        evs = register(*turn(0, 2, 'a'), *turn(130, 131, 'a'), *b)
        m = T.measure(evs, WHOLE, WHOLE)
        self.assertEqual([(a, b_) for a, b_, _ in m['asked']], [(at(61), at(130))])

    def test_the_same_long_gap_in_two_sessions_is_asked_once(self):
        evs = register(*turn(0, 2, 'a'), *turn(4000, 4001, 'a'), *turn(1, 3, 'b'), *turn(4002, 4003, 'b'))
        m = T.measure(evs, WHOLE, WHOLE)
        self.assertEqual([(a, b) for a, b, _ in m['asked']], [(at(3), at(4000))])

    def test_a_long_agent_stretch_in_another_session_is_taken_out_of_the_question(self):
        evs = register(*turn(0, 2, 'a'), *turn(100, 101, 'a'), *turn(3, 90, 'b'))
        m = T.measure(evs, WHOLE, WHOLE)
        self.assertEqual(m['asked'], [])          # 2–3 and 90–100 are left, both under the pause threshold

    def test_the_guard_lists_long_and_open_stretches_with_what_subagents_cover(self):
        evs = register(*turn(0, 69, 'a'), (2, 'SubagentStart', 'a', 'x'), (69, 'SubagentStop', 'a', 'x'), (80, 'UserPromptSubmit', 'b'), (82, 'SubagentStop', 'b', 'y'))
        m = T.measure(evs, WHOLE, WHOLE, card='F01')
        self.assertEqual([(a, b, o, c) for a, b, o, c, _ in m['guard']], [(at(0), at(69), False, 67 * M), (at(80), at(82), True, 0)])
        self.assertEqual(m['agent'], 71 * M)

    def test_a_correction_replaces_the_stretch_but_never_goes_under_its_subagents(self):
        evs = register(*turn(0, 600, 'a'), (2, 'SubagentStart', 'a', 'x'), (42, 'SubagentStop', 'a', 'x'))
        for said, expected in ((68, 68), (10, 40)):
            m = T.measure(evs + [answer('F01', 'agent', said, 0)], WHOLE, WHOLE, card='F01')
            self.assertEqual((m['agent'], m['agent_raw']), (expected * M, 600 * M))

    def test_windows_clip_each_count(self):
        evs = register(*turn(0, 4, 'a'), *turn(10, 14, 'a'), *turn(20, 24, 'a'))
        m = T.measure(evs, (at(2), at(12)), (at(12), at(22)))
        self.assertEqual((m['agent'], m['person_measured']), (4 * M, 10 * M))

    def test_changing_a_threshold_computes_again_and_keeps_the_answers(self):
        evs = register(*turn(0, 2, 'a'), *turn(17, 18, 'a'), *turn(65, 66, 'a')) + [answer('F01', 'pause', 5, 2), answer('F01', 'pause', 20, 18)]
        wide = T.measure(evs, WHOLE, WHOLE, pause=20 * M, card='F01')      # the 15-minute pause is measured: its answer is ignored
        self.assertEqual((wide['person_measured'], wide['person_declared'], wide['person_unassigned']), (19 * M, 20 * M, 0))
        narrow = T.measure(evs, WHOLE, WHOLE, pause=10 * M, card='F01')    # now it is asked, and the answer is there
        self.assertEqual((narrow['person_measured'], narrow['person_declared'], narrow['person_unassigned']), (4 * M, 25 * M, 0))

    def test_durations(self):
        self.assertEqual([T.seconds(x) for x in ('20m', '1h', '1h30', '90s', 'soon')], [1200, 3600, 5400, 90, None])


REGISTER = os.environ.get('VARCO_TEST_REGISTER')


@unittest.skipUnless(REGISTER and os.path.exists(REGISTER), 'no reference register (VARCO_TEST_REGISTER)')
class ReferenceRegister(unittest.TestCase):
    """The values of the plan (revision 5), computed on the reference register."""

    @classmethod
    def setUpClass(cls):
        cls.evs = T.load(REGISTER)[:582]   # the register has grown since: the reference is its first 582 rows
        cls.sts, cls.pauses = T.stretches(cls.evs)
        cls.whole = (cls.evs[0]['t'], cls.evs[-1]['t'])

    def measure(self, pause, watch):
        return T.measure(self.evs, self.whole, self.whole, pause * M, watch * M)

    def test_messages_and_pauses(self):
        stops = {}
        for e in self.evs:
            if e['event'] == 'SubagentStop' and e.get('agent_type'):
                stops.setdefault(e['session_id'], []).append(e['t'])
        prompts = [e for e in self.evs if e['event'] == 'UserPromptSubmit']
        hand = [e for e in prompts if not any(0 <= (e['t'] - t).total_seconds() <= T.IDLE_AUTO for t in stops.get(e['session_id'], []))]
        self.assertEqual((len(self.evs), len(prompts), len(hand), len(self.pauses)), (582, 160, 112, 99))
        self.assertEqual(sorted(T.hm(T.length(p)) for p in self.pauses if T.length(p) > 3600), ['15h57', '2h08', '72h21', '74h49'])

    def test_agent(self):
        short = [s for s in self.sts if T.length(s) <= 3600]
        self.assertEqual((len(self.sts), T.hm(sum(map(T.length, short))), T.hm(T.total(short))), (108, '4h55', '4h37'))
        self.assertEqual([T.hm(T.length(s)) for s in self.sts if T.length(s) > 3600], ['1h09', '15h36'])
        subs = T.subagents(self.evs)
        self.assertEqual((len(subs), T.hm(T.total(short + subs))), (50, '6h57'))
        self.assertEqual([(T.hm(T.length(g)), T.hm(g[3])) for g in self.measure(20, 5)['guard']], [('1h09', '1h07'), ('15h36', '0h40')])

    def test_person_by_thresholds(self):
        expected = {(20, 5): ('3h06', '4h04', 5, 1, '0h47', 13, '3h50'), (20, 10): ('3h06', '4h27', 5, 1, '0h47', 10, '3h27'),
                    (10, 5): ('2h03', '3h02', 10, 6, '2h01', 13, '3h50')}
        for (pause, watch), want in expected.items():
            under = [p for p in self.pauses if T.length(p) <= pause * M]
            over = [p for p in self.pauses if T.length(p) > pause * M]
            mid = [p for p in over if T.length(p) <= 3600]
            long_ = [s for s in self.sts if watch * M < T.length(s) <= 3600]
            got = (T.hm(T.total(under)), T.hm(self.measure(pause, watch)['person_measured']), len(over), len(mid),
                   T.hm(sum(map(T.length, mid))), len(long_), T.hm(sum(map(T.length, long_))))
            self.assertEqual(got, want, f'pause {pause}, watch {watch}')

    def test_questions(self):
        # three days in two sessions are asked once; the 2h08 pause, covered by work elsewhere, adds no question of its own
        asked = self.measure(20, 5)['asked']
        self.assertEqual([T.hm((b - a).total_seconds()) for a, b, _ in asked], ['71h32', '0h45', '0h47'])
        self.assertEqual(sum(1 for a, b, _ in asked if (b - a).total_seconds() > 86400), 1)

    def test_a_new_threshold_needs_only_the_register(self):
        size = os.path.getsize(REGISTER)
        self.assertEqual((T.hm(self.measure(20, 5)['person_measured']), T.hm(self.measure(10, 5)['person_measured'])), ('4h04', '3h02'))
        self.assertEqual(os.path.getsize(REGISTER), size)


if __name__ == '__main__':
    unittest.main()
