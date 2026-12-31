/-
  mutual Sync: the gap written in the file satisfies the promise.

  Plain summary
  -------------
  Two devices each have a clock. The clocks differ by an unknown amount, the
  "offset". The follower asks the leader for the time, and four instants are
  stamped:

      t1   follower's clock, just before the question is sent
      t2   leader's clock,   just after the question has arrived
      t3   leader's clock,   just before the answer is sent
      t4   follower's clock, just after the answer has arrived

  The standard calls the four stamps f_send, l_recv, l_send and f_recv.
  From these four numbers an interval [lo, hi] is computed. (In the standard
  the program that creates the session file does this, not the follower.)
  This file proves that the true offset was at most hi when the question was
  sent, and at least lo when the answer was received, however long the two
  messages were on the way. At a later instant it still lies between lo - D and
  hi + D, where D is how far the two clocks can have drifted apart since the
  exchange began. If D is a valid bound on this drift, the "gap" given with a
  time is therefore never smaller than the real error of the translation
  between the two clocks. Part 2 (`MutualSyncRecord.lean`) proves the exact
  arithmetic of the standard, with its rounding. Part 4
  (`MutualSyncClocks.lean`) derives D from the two clock figures.

  What is assumed, and therefore NOT proved here
  ----------------------------------------------
  A1  The clocks never run backwards.
  A2  Each stamp errs on the safe side: t1 and t3 are read no later than the
      message really leaves, t2 and t4 no earlier than it really arrives.
  A3  Inside the window under consideration, the two clocks drift apart by at
      most D. D is not a constant. The window runs from the exchange to the row
      that is being translated, so D grows with the age of the row.
  A4  The answer really comes from the leader and belongs to this question.

  What this file does not say
  ---------------------------
  It does not state that the gap is small. That depends on the radio, and the
  properties of a radio are established by measurement, not by proof.
  It does not cover a method in which the leader only broadcasts and no device
  answers, because without a round trip there is no interval.
  It does not check any firmware. It checks the rule that the firmware has to
  follow.
  It does not cover the delay between a physical event and its stamp inside one
  device. That delay is the subject of a separate promise.
  It states nothing once one of the conditions A1 to A4 is violated. The last
  section shows three ways in which one can be violated: an old answer that is
  replayed, a send stamp that is read too late, and a D that is too small for
  the age of the row.

  Units
  -----
  A clock shows whole units (nanoseconds in a recording), so every number here is
  an integer. The offset is the difference between what the two clocks show at the
  same instant. Both are rounded to whole units, so the drift bound D has to cover
  the rounding as well: round the physical drift up and add one unit.
  "Real time" is an index that no device can read. It only puts events in order.

  Checked with Lean 4, core library only (no Mathlib):
      lean MutualSyncBound.lean
  Lean prints one line for each `#print axioms` at the end (twenty lines), and
  nothing else.
  An error, or the word `sorryAx` in those lines, would mean that a statement
  was not proved.
-/

namespace MutualSync

/-- A clock: for each real instant, the number the clock shows. -/
abbrev Clock := Int → Int

/-- A1. The clock never runs backwards. -/
def NeverBackwards (c : Clock) : Prop :=
  ∀ a b : Int, a ≤ b → c a ≤ c b

/-- How far the leader's clock is ahead of the follower's at real instant `s`. -/
def offset (L F : Clock) (s : Int) : Int := L s - F s

/-- The four stamps of one exchange. -/
structure Stamps where
  t1 : Int
  t2 : Int
  t3 : Int
  t4 : Int

/-- Lower end of the interval: the leader's clock is ahead by at least this much. -/
def Stamps.lo (e : Stamps) : Int := e.t3 - e.t4

/-- Upper end of the interval: the leader's clock is ahead by at most this much. -/
def Stamps.hi (e : Stamps) : Int := e.t2 - e.t1

/-- Twice the estimate. The estimate is the midpoint of the interval; it is kept
doubled so that no halves appear. -/
def Stamps.twiceMid (e : Stamps) : Int := e.lo + e.hi

/-- Width of the interval. -/
def Stamps.width (e : Stamps) : Int := e.hi - e.lo

/-- A2 and A4 for one exchange. The stamps were read from the correct clocks at the
real instants `s1 … s4`. The question was stamped as sent no later than it was
stamped as received, and so was the answer. -/
structure Honest (L F : Clock) (e : Stamps) (s1 s2 s3 s4 : Int) : Prop where
  read1 : e.t1 = F s1
  read2 : e.t2 = L s2
  read3 : e.t3 = L s3
  read4 : e.t4 = F s4
  question_sent_before_received : s1 ≤ s2
  answer_sent_before_received : s3 ≤ s4

/-- A3. Inside the window `[a, b]` of real time the offset changes by at most `D`,
in either direction (the statement is made for every ordered pair of instants).
`D` bounds the total change over the window; it is not a rate. -/
def DriftAtMost (L F : Clock) (D a b : Int) : Prop :=
  ∀ s s' : Int, a ≤ s → s ≤ b → a ≤ s' → s' ≤ b →
    offset L F s - offset L F s' ≤ D

/-- Why A2 is called "the safe side". If the send stamp is read at `s1`, no later
than the real departure `dep`, and the receive stamp is read at `s2`, no earlier
than the real arrival `arr`, the two readings are in the correct order. This does
not depend on what the software did in between. A send stamp that is read early, or
a receive stamp that is read late, widens the interval, which remains correct. The
opposite errors (a send stamp read after the message left, a receive stamp dated
back) violate A2. -/
theorem safe_side_stamps (s1 dep arr s2 : Int)
    (h1 : s1 ≤ dep) (travel : dep ≤ arr) (h2 : arr ≤ s2) : s1 ≤ s2 := by
  omega

/-- The width of the interval is the round trip measured on the follower's clock,
less the time for which the leader held the question before it answered. -/
theorem width_is_round_trip (e : Stamps) :
    e.width = (e.t4 - e.t1) - (e.t3 - e.t2) := by
  simp only [Stamps.width, Stamps.hi, Stamps.lo]
  omega

/-- Theorem 1. When the question was stamped as sent, the leader's clock was ahead
by at most `hi`. -/
theorem upper_end (L F : Clock) (hL : NeverBackwards L) (e : Stamps)
    (s1 s2 s3 s4 : Int) (h : Honest L F e s1 s2 s3 s4) :
    offset L F s1 ≤ e.hi := by
  have := hL s1 s2 h.question_sent_before_received
  simp only [offset, Stamps.hi, h.read1, h.read2]
  omega

/-- Theorem 2. When the answer was stamped as received, the leader's clock was ahead
by at least `lo`. -/
theorem lower_end (L F : Clock) (hL : NeverBackwards L) (e : Stamps)
    (s1 s2 s3 s4 : Int) (h : Honest L F e s1 s2 s3 s4) :
    e.lo ≤ offset L F s4 := by
  have := hL s3 s4 h.answer_sent_before_received
  simp only [offset, Stamps.lo, h.read3, h.read4]
  omega

/-- Theorem 3, the interval. At every instant `s` of the window, the true offset
lies between `lo - D` and `hi + D`. -/
theorem offset_in_interval (L F : Clock) (hL : NeverBackwards L) (e : Stamps)
    (s1 s2 s3 s4 : Int) (h : Honest L F e s1 s2 s3 s4)
    (D a b : Int) (hD : DriftAtMost L F D a b)
    (ha1 : a ≤ s1) (h1b : s1 ≤ b) (ha4 : a ≤ s4) (h4b : s4 ≤ b)
    (s : Int) (has : a ≤ s) (hsb : s ≤ b) :
    e.lo - D ≤ offset L F s ∧ offset L F s ≤ e.hi + D := by
  have up := upper_end L F hL e s1 s2 s3 s4 h
  have low := lower_end L F hL e s1 s2 s3 s4 h
  have d1 := hD s s1 has hsb ha1 h1b
  have d4 := hD s4 s ha4 h4b has hsb
  constructor <;> omega

/-- Theorem 4, translating a timestamp. If the follower stamps an event with `x`,
the leader's clock showed a value between `x + lo - D` and `x + hi + D` at that
instant. This is the statement on which a recording relies. -/
theorem leader_time_in_interval (L F : Clock) (hL : NeverBackwards L) (e : Stamps)
    (s1 s2 s3 s4 : Int) (h : Honest L F e s1 s2 s3 s4)
    (D a b : Int) (hD : DriftAtMost L F D a b)
    (ha1 : a ≤ s1) (h1b : s1 ≤ b) (ha4 : a ≤ s4) (h4b : s4 ≤ b)
    (s : Int) (has : a ≤ s) (hsb : s ≤ b)
    (x : Int) (hx : x = F s) :
    x + e.lo - D ≤ L s ∧ L s ≤ x + e.hi + D := by
  have := offset_in_interval L F hL e s1 s2 s3 s4 h D a b hD ha1 h1b ha4 h4b s has hsb
  simp only [offset] at this
  omega

/-- Theorem 5, the gap satisfies the promise. With the midpoint of the interval as
the estimate, and half the width plus the drift as the gap, the true offset differs
from the estimate by at most the gap. (Both sides are doubled.) -/
theorem gap_is_honest (L F : Clock) (hL : NeverBackwards L) (e : Stamps)
    (s1 s2 s3 s4 : Int) (h : Honest L F e s1 s2 s3 s4)
    (D a b : Int) (hD : DriftAtMost L F D a b)
    (ha1 : a ≤ s1) (h1b : s1 ≤ b) (ha4 : a ≤ s4) (h4b : s4 ≤ b)
    (s : Int) (has : a ≤ s) (hsb : s ≤ b) :
    2 * offset L F s - e.twiceMid ≤ e.width + 2 * D ∧
    e.twiceMid - 2 * offset L F s ≤ e.width + 2 * D := by
  have := offset_in_interval L F hL e s1 s2 s3 s4 h D a b hD ha1 h1b ha4 h4b s has hsb
  simp only [Stamps.twiceMid, Stamps.width]
  omega

/-- Theorem 5 for the numbers that are actually written. A file contains whole
numbers, so the midpoint is rounded down and half the width is rounded up. The true
offset differs from the written estimate by at most the written gap. -/
theorem written_gap_is_honest (L F : Clock) (hL : NeverBackwards L) (e : Stamps)
    (s1 s2 s3 s4 : Int) (h : Honest L F e s1 s2 s3 s4)
    (D a b : Int) (hD : DriftAtMost L F D a b)
    (ha1 : a ≤ s1) (h1b : s1 ≤ b) (ha4 : a ≤ s4) (h4b : s4 ≤ b)
    (s : Int) (has : a ≤ s) (hsb : s ≤ b) :
    offset L F s - e.twiceMid / 2 ≤ (e.width + 1) / 2 + D ∧
    e.twiceMid / 2 - offset L F s ≤ (e.width + 1) / 2 + D := by
  have := offset_in_interval L F hL e s1 s2 s3 s4 h D a b hD ha1 h1b ha4 h4b s has hsb
  simp only [Stamps.twiceMid, Stamps.width]
  omega

/-- The rule for the "inside" mark: the gap is at most the bar (for example 1 ms).
Doubled, like the gap. -/
def insideBar (e : Stamps) (D bar : Int) : Prop := e.width + 2 * D ≤ 2 * bar

/-- Theorem 6, the "inside" mark. If a row is marked inside the bar, its estimate is
within the bar of the true offset. Nothing is assumed about how long the messages
travelled. -/
theorem inside_mark_sound (L F : Clock) (hL : NeverBackwards L) (e : Stamps)
    (s1 s2 s3 s4 : Int) (h : Honest L F e s1 s2 s3 s4)
    (D a b : Int) (hD : DriftAtMost L F D a b)
    (ha1 : a ≤ s1) (h1b : s1 ≤ b) (ha4 : a ≤ s4) (h4b : s4 ≤ b)
    (s : Int) (has : a ≤ s) (hsb : s ≤ b)
    (bar : Int) (hin : insideBar e D bar) :
    2 * offset L F s - e.twiceMid ≤ 2 * bar ∧
    e.twiceMid - 2 * offset L F s ≤ 2 * bar := by
  have := gap_is_honest L F hL e s1 s2 s3 s4 h D a b hD ha1 h1b ha4 h4b s has hsb
  unfold insideBar at hin
  omega

/-- Theorem 7, any other estimate. A finer method (for example one that listens to
many radio messages) may supply its own estimate `g`. The gap to write with `g` is
the distance from `g` to the farther end of the interval, because the true offset
differs from `g` by at most that distance. With the midpoint as the estimate this is
Theorem 5 again. -/
theorem gap_for_any_estimate (L F : Clock) (hL : NeverBackwards L) (e : Stamps)
    (s1 s2 s3 s4 : Int) (h : Honest L F e s1 s2 s3 s4)
    (D a b : Int) (hD : DriftAtMost L F D a b)
    (ha1 : a ≤ s1) (h1b : s1 ≤ b) (ha4 : a ≤ s4) (h4b : s4 ≤ b)
    (s : Int) (has : a ≤ s) (hsb : s ≤ b)
    (g : Int) :
    offset L F s - g ≤ (e.hi + D) - g ∧ g - offset L F s ≤ g - (e.lo - D) := by
  have := offset_in_interval L F hL e s1 s2 s3 s4 h D a b hD ha1 h1b ha4 h4b s has hsb
  omega

/-- Theorem 8, a check on the finer method. If its estimate `g` lies outside the
interval, then `g` is not the true offset. The device can run this check on every
estimate, so a finer method that has failed, or was deceived, is detected as soon as
its estimate leaves the interval. -/
theorem estimate_outside_is_wrong (L F : Clock) (hL : NeverBackwards L) (e : Stamps)
    (s1 s2 s3 s4 : Int) (h : Honest L F e s1 s2 s3 s4)
    (D a b : Int) (hD : DriftAtMost L F D a b)
    (ha1 : a ≤ s1) (h1b : s1 ≤ b) (ha4 : a ≤ s4) (h4b : s4 ≤ b)
    (s : Int) (has : a ≤ s) (hsb : s ≤ b)
    (g : Int) (hout : g < e.lo - D ∨ e.hi + D < g) :
    g ≠ offset L F s := by
  have := offset_in_interval L F hL e s1 s2 s3 s4 h D a b hD ha1 h1b ha4 h4b s has hsb
  omega

/-- Theorem 9, any delay. Let the question travel for `d1` and the answer for
`d2`, any amounts that are not negative. The offset is at most `hi` when the
question is sent and at least `lo` when the answer is received. The two delays need
not be equal. -/
theorem any_delay (L F : Clock) (hL : NeverBackwards L)
    (s1 s3 d1 d2 : Int) (hd1 : 0 ≤ d1) (hd2 : 0 ≤ d2) :
    offset L F s1 ≤ (Stamps.mk (F s1) (L (s1 + d1)) (L s3) (F (s3 + d2))).hi ∧
    (Stamps.mk (F s1) (L (s1 + d1)) (L s3) (F (s3 + d2))).lo ≤ offset L F (s3 + d2) := by
  have h : Honest L F (Stamps.mk (F s1) (L (s1 + d1)) (L s3) (F (s3 + d2)))
      s1 (s1 + d1) s3 (s3 + d2) :=
    ⟨rfl, rfl, rfl, rfl, by omega, by omega⟩
  exact ⟨upper_end L F hL _ _ _ _ _ h, lower_end L F hL _ _ _ _ _ h⟩

/-- Theorem 10, the effect of a delay. With the other three stamps unchanged, an
answer that arrives later can only widen the interval, never narrow it. The security
statement does not rest on this theorem but on Theorems 6 and 9: an attacker who can
only delay messages cannot produce an incorrect "inside" mark, because Theorem 6
holds for every delay. Such an attacker can, however, make the interval so wide that
the mark becomes "outside". -/
theorem late_answer_only_widens (F : Clock) (hF : NeverBackwards F)
    (t1 t2 t3 s4 s4' : Int) (hlate : s4 ≤ s4') :
    (Stamps.mk t1 t2 t3 (F s4)).width ≤ (Stamps.mk t1 t2 t3 (F s4')).width := by
  have := hF s4 s4' hlate
  simp only [Stamps.width, Stamps.hi, Stamps.lo]
  omega

/-- The same for a question that arrives later, again with the other three stamps
unchanged. -/
theorem late_question_only_widens (L : Clock) (hL : NeverBackwards L)
    (t1 t3 t4 s2 s2' : Int) (hlate : s2 ≤ s2') :
    (Stamps.mk t1 (L s2) t3 t4).width ≤ (Stamps.mk t1 (L s2') t3 t4).width := by
  have := hL s2 s2' hlate
  simp only [Stamps.width, Stamps.hi, Stamps.lo]
  omega

/-- Theorem 11, two exchanges. Both intervals contain the true offset, so the device
may keep the tighter of the two lower ends and the tighter of the two upper ends. -/
theorem two_exchanges (L F : Clock) (hL : NeverBackwards L)
    (e1 e2 : Stamps) (p1 p2 p3 p4 q1 q2 q3 q4 : Int)
    (h1 : Honest L F e1 p1 p2 p3 p4) (h2 : Honest L F e2 q1 q2 q3 q4)
    (D a b : Int) (hD : DriftAtMost L F D a b)
    (hp1 : a ≤ p1 ∧ p1 ≤ b) (hp4 : a ≤ p4 ∧ p4 ≤ b)
    (hq1 : a ≤ q1 ∧ q1 ≤ b) (hq4 : a ≤ q4 ∧ q4 ≤ b)
    (s : Int) (has : a ≤ s) (hsb : s ≤ b) :
    e1.lo - D ≤ offset L F s ∧ e2.lo - D ≤ offset L F s ∧
    offset L F s ≤ e1.hi + D ∧ offset L F s ≤ e2.hi + D := by
  have i1 := offset_in_interval L F hL e1 p1 p2 p3 p4 h1 D a b hD
    hp1.1 hp1.2 hp4.1 hp4.2 s has hsb
  have i2 := offset_in_interval L F hL e2 q1 q2 q3 q4 h2 D a b hD
    hq1.1 hq1.2 hq4.1 hq4.2 s has hsb
  exact ⟨i1.1, i2.1, i1.2, i2.2⟩

/-- Theorem 12, impossible readings. If two intervals do not overlap, one of the
conditions A1 to A4 was violated: a clock was stepped, a stamp is incorrect, the
drift is larger than `D`, or a message is not what it appears to be. The mark must
then be "unknown", and no number may be chosen. -/
theorem disjoint_intervals_impossible (L F : Clock) (hL : NeverBackwards L)
    (e1 e2 : Stamps) (p1 p2 p3 p4 q1 q2 q3 q4 : Int)
    (h1 : Honest L F e1 p1 p2 p3 p4) (h2 : Honest L F e2 q1 q2 q3 q4)
    (D a b : Int) (hD : DriftAtMost L F D a b)
    (hp1 : a ≤ p1 ∧ p1 ≤ b) (hp4 : a ≤ p4 ∧ p4 ≤ b)
    (hq1 : a ≤ q1 ∧ q1 ≤ b) (hq4 : a ≤ q4 ∧ q4 ≤ b)
    (hwin : a ≤ b)
    (hbad : e2.hi + D < e1.lo - D) : False := by
  have i := two_exchanges L F hL e1 e2 p1 p2 p3 p4 q1 q2 q3 q4 h1 h2 D a b hD
    hp1 hp4 hq1 hq4 a (Int.le_refl a) hwin
  omega

/-- A3 written as a rate, which is how a device can use it. Over any stretch of
the window the offset changes by at most `R` units for every `K` units that pass on
the follower's own clock, plus `c` units for rounding. Example: `R = 40`,
`K = 1 000 000` is 40 parts per million. -/
def DriftRateAtMost (L F : Clock) (R K c a b : Int) : Prop :=
  ∀ s s' : Int, a ≤ s → s ≤ s' → s' ≤ b →
    K * (offset L F s' - offset L F s) ≤ R * (F s' - F s) + K * c ∧
    K * (offset L F s - offset L F s') ≤ R * (F s' - F s) + K * c

/-- Theorem 13, D grows with the age of the row. If the drift is bounded by a
rate, then any `D` that is at least rate × (time on the follower's clock from the
start of the window to its end) + `c` is a valid `D` for that window. A device
reads both ends of the window from its own clock, so it can compute this `D`. -/
theorem drift_from_rate (L F : Clock) (hF : NeverBackwards F) (R K c a b D : Int)
    (hK : 0 < K) (hR : 0 ≤ R)
    (hrate : DriftRateAtMost L F R K c a b)
    (hD : R * (F b - F a) + K * c ≤ K * D) :
    DriftAtMost L F D a b := by
  intro s s' has hsb has' hs'b
  have key : ∀ u v : Int, a ≤ u → u ≤ v → v ≤ b →
      R * (F v - F u) + K * c ≤ K * D := by
    intro u v hau huv hvb
    have h1 : F a ≤ F u := hF a u hau
    have h2 : F v ≤ F b := hF v b hvb
    have h3 : F v - F u ≤ F b - F a := by omega
    have h4 : R * (F v - F u) ≤ R * (F b - F a) := Int.mul_le_mul_of_nonneg_left h3 hR
    omega
  cases Int.le_total s s' with
  | inl h =>
    have r := (hrate s s' has h hs'b).2
    have k := key s s' has h hs'b
    exact Int.le_of_mul_le_mul_left (Int.le_trans r k) hK
  | inr h =>
    have r := (hrate s' s has' h hsb).1
    have k := key s' s has' h hsb
    exact Int.le_of_mul_le_mul_left (Int.le_trans r k) hK

/-! ## The worked example of the standard, in microseconds

The follower sends at 10 000.0 ms on its own clock. The leader receives at
25 000.3 ms and answers at 25 000.5 ms on its clock. The follower receives the
answer at 10 000.6 ms. -/

def worked : Stamps := ⟨10000000, 25000300, 25000500, 10000600⟩

/-- The leader's clock is ahead by at least 14 999.9 ms … -/
example : worked.lo = 14999900 := by decide
/-- … and by at most 15 000.3 ms. -/
example : worked.hi = 15000300 := by decide
/-- The estimate is the midpoint: 15 000.1 ms. -/
example : worked.twiceMid = 2 * 15000100 := by decide
/-- The interval is 0.4 ms wide, so the estimate is within 0.2 ms of the true
offset. -/
example : worked.width = 400 := by decide
/-- With up to 0.04 ms of drift the gap is 0.24 ms, inside a bar of 1 ms. -/
example : insideBar worked 40 1000 := by
  show worked.width + 2 * 40 ≤ 2 * 1000
  decide
/-- The same exchange with an answer that is delayed by 5 ms is not inside the bar. -/
example : ¬ insideBar ⟨10000000, 25000300, 25000500, 10005600⟩ 40 1000 := by
  show ¬ ((Stamps.mk 10000000 25000300 25000500 10005600).width + 2 * 40 ≤ 2 * 1000)
  decide

/-! ## The assumptions can all hold at once

A theorem whose assumptions can never be satisfied states nothing. The two small
examples below, called world 1 and world 2, satisfy all of A1 to A4.

World 1. The leader's clock is 15 units ahead and both clocks run at the same
rate. The stamps of one exchange are 0, 18, 20 and 6, so the interval is
[14, 18], and the true offset, 15, is inside it. -/

def leaderExample : Clock := fun s => s + 15
def followerExample : Clock := fun s => s

example : NeverBackwards leaderExample := by
  intro a b h
  simp only [leaderExample]
  omega

example : DriftAtMost leaderExample followerExample 0 0 100 := by
  intro s s' _ _ _ _
  simp only [offset, leaderExample, followerExample]
  omega

example : Honest leaderExample followerExample ⟨0, 18, 20, 6⟩ 0 3 5 6 :=
  ⟨rfl, rfl, rfl, rfl, by decide, by decide⟩

example : (Stamps.mk 0 18 20 6).lo = 14 ∧ (Stamps.mk 0 18 20 6).hi = 18 := by decide

/-! World 2. The leader's clock runs faster: it gains one unit in every thousand.
The question travels for 300 units and the answer for 100, so the two directions
are far from equal. The offset is 17 during the exchange and has grown to 24 by
instant 9000. Theorem 3 still holds, with D = 10 for the window from 0 to 10 000. -/

def fastLeader : Clock := fun s => s + 15 + s / 1000

theorem fastLeader_never_backwards : NeverBackwards fastLeader := by
  intro a b h
  simp only [fastLeader]
  omega

theorem world2_drift : DriftAtMost fastLeader followerExample 10 0 10000 := by
  intro s s' _ _ _ _
  simp only [offset, fastLeader, followerExample]
  omega

/-- Question stamped at 2000, received at 2300; answer stamped at 2500, received
at 2600. -/
def world2 : Stamps := ⟨2000, 2317, 2517, 2600⟩

theorem world2_honest : Honest fastLeader followerExample world2 2000 2300 2500 2600 :=
  ⟨by decide, by decide, by decide, by decide, by decide, by decide⟩

example : world2.lo = -83 ∧ world2.hi = 317 := by decide
example : offset fastLeader followerExample 2000 = 17 := by decide
example : offset fastLeader followerExample 9000 = 24 := by decide

/-- Theorem 3 applied in world 2: at instant 9000 the true offset, 24, lies between
-83 - 10 and 317 + 10. -/
example :
    world2.lo - 10 ≤ offset fastLeader followerExample 9000 ∧
    offset fastLeader followerExample 9000 ≤ world2.hi + 10 :=
  offset_in_interval fastLeader followerExample fastLeader_never_backwards world2
    2000 2300 2500 2600 world2_honest 10 0 10000 world2_drift
    (by decide) (by decide) (by decide) (by decide) 9000 (by decide) (by decide)

/-! ## What happens when an assumption is dropped

Three small cases follow. In each of them one condition is violated and the
interval is incorrect. They show that conditions A2, A3 and A4 are needed, and
what the firmware must never do. All three use world 1 (true offset 15) or
world 2. -/

/-- An old answer that is replayed (A4 violated). The answer stamps 18 and 20 come
from an exchange long ago. They are combined with a new question, sent at 1000 and
answered at 1006. The interval is [-986, -982]. It is narrow and appears valid, but
the true offset, 15, is far outside it. This is why every question carries a fresh
number that the answer has to repeat, and why the answer has to be checked. -/
example :
    (Stamps.mk 1000 18 20 1006).lo = -986 ∧ (Stamps.mk 1000 18 20 1006).hi = -982 ∧
    offset leaderExample followerExample 1000 = 15 := by decide

/-- A send stamp that is read too late (A2 violated). The question really left at
instant 0, and the leader received it at instant 1 (its clock showed 16). The
follower, however, read its "send" stamp only at instant 4. The answer left at
instant 2 (leader's clock 17) and was stamped as received at instant 8. The interval
is [9, 12], and the true offset, 15, is outside it. A send stamp must therefore be
read before the message is handed to the radio, never in a "sending done"
callback. -/
example :
    (Stamps.mk 4 16 17 8).lo = 9 ∧ (Stamps.mk 4 16 17 8).hi = 12 ∧
    offset leaderExample followerExample 0 = 15 := by decide

/-- A D that is too small for the age of the row (A3 violated). In world 2 a quick
exchange around instant 2000 gives the interval [16, 18], and the true offset is
then 17. A row at instant 9000 comes 7000 units later, when the offset is 24. With
D = 1 the row would be translated with the interval [15, 19], which is incorrect.
Theorem 13 requires a D that grows with the age of the row. -/
example :
    (Stamps.mk 2000 2018 2019 2003).lo = 16 ∧ (Stamps.mk 2000 2018 2019 2003).hi = 18 ∧
    offset fastLeader followerExample 2001 = 17 ∧
    ¬ (offset fastLeader followerExample 9000 ≤ (Stamps.mk 2000 2018 2019 2003).hi + 1) := by
  decide

end MutualSync

/-! Print what every theorem depends on. Lean should list only its three
standard axioms (propext, Classical.choice, Quot.sound) or fewer; `sorryAx` would
mean that a proof is missing. -/
#print axioms MutualSync.safe_side_stamps
#print axioms MutualSync.width_is_round_trip
#print axioms MutualSync.upper_end
#print axioms MutualSync.lower_end
#print axioms MutualSync.offset_in_interval
#print axioms MutualSync.leader_time_in_interval
#print axioms MutualSync.gap_is_honest
#print axioms MutualSync.written_gap_is_honest
#print axioms MutualSync.inside_mark_sound
#print axioms MutualSync.gap_for_any_estimate
#print axioms MutualSync.estimate_outside_is_wrong
#print axioms MutualSync.any_delay
#print axioms MutualSync.late_answer_only_widens
#print axioms MutualSync.late_question_only_widens
#print axioms MutualSync.two_exchanges
#print axioms MutualSync.disjoint_intervals_impossible
#print axioms MutualSync.drift_from_rate
#print axioms MutualSync.fastLeader_never_backwards
#print axioms MutualSync.world2_drift
#print axioms MutualSync.world2_honest
