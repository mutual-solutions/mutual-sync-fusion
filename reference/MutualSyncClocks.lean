/-
  mutual Sync, part 4: from clock figures to the drift rule.

  Parts 1 and 2 assume two things about the clocks:
    A1  neither clock runs backwards;
    A3  the offset between them changes by at most R parts per million of the
        time that passes on the follower's clock, plus 2 units.
  A maker does not state A3, but one figure for each clock: "this clock gains
  or loses at most P parts per million of the true time that passes" (rule S13
  of the standard). The standard then sets

      R = (figure of the leader) + (figure of the follower) + 2.

  This file proves that A1 and A3 follow from the two figures.

  The model
  ---------
  An ideal clock is a clock that can be read much more finely than a device
  reads it. Here it is read in millionths of a nanosecond, and true time is
  counted in the same unit. Two things are assumed about an ideal clock:

    - it never runs backwards;
    - between any two instants it advances by the true time that passed, to
      within P parts per million of it (`RateWithin`). Because even the fine
      reading is a whole number, one unit of rounding is allowed on each side.

  A device does not read its clock that finely: it reads whole nanoseconds and
  drops the fraction (`shown c`).

  What is proved
  --------------
  1. A shown clock never runs backwards. (`shown_never_backwards`)
  2. For two shown clocks with figures PL and PF, with PL + PF at most 998, the
     offset between them changes by at most (PL + PF + 2) parts per million of
     the time that passes on the follower's shown clock, plus 2 nanoseconds.
     This is A3 with the allowance of rule S13. (Theorem 26)
  3. The promise of part 2 therefore holds for any two such clocks, with
     nothing assumed about drift. (Theorem 27)
  4. The model is not empty: a clock that gains 20 parts per million and one
     that loses 20 parts per million are ideal clocks with figure 20. Together
     they give the allowance 42 of the worked example. (`example_allowance_42`)
  5. A clock figure cannot be negative. (`figure_nonneg`)
  6. Rule S13 requires a clock to keep its figure "over any part of a session",
     and states nothing about the time before and after. An ideal clock, as
     defined above, keeps it between any two instants. The last section shows
     that what the rule requires is enough: two clocks that keep their figures
     from instant `a` to instant `b` satisfy A1 and A3 on that stretch.
     (`IdealClockOn`, `held_never_backwards`, `drift_held`. Part 6 uses them
     for Theorem 36.)

  What the two additions are for
  ------------------------------
  The "+ 2 nanoseconds" covers the dropped fractions: the change of the offset
  uses four readings, and their dropped fractions can add up to almost 2 ns. The
  "+ 2" in the allowance compensates for measuring the stretch on the follower's
  own clock, which itself runs at a slightly wrong rate and drops fractions.

  What is NOT covered
  -------------------
  - A clock that advances in steps larger than one nanosecond. The standard
    covers such a clock in rules S4 and S10, by an argument in words.
  - Whether a real clock stays within its stated figure. Only a test can show
    that.

  Checked with Lean 4, core library only (no Mathlib). Compile parts 1 and 2
  first:
      lean -o MutualSyncBound.olean MutualSyncBound.lean
      LEAN_PATH=. lean -o MutualSyncRecord.olean MutualSyncRecord.lean
      LEAN_PATH=. lean MutualSyncClocks.lean
-/
import MutualSyncRecord

namespace MutualSync

/-- The ideal clock `c`, read in millionths of a nanosecond, stays within `P`
parts per million of true time: between any two instants it advances by the true
time that passed, to within `P` parts per million of it and one unit of rounding. -/
def RateWithin (c : Clock) (P : Int) : Prop :=
  ∀ s s' : Int, s ≤ s' →
    1000000 * (c s' - c s) ≤ 1000000 * (s' - s) + P * (s' - s) + 1000000 ∧
    1000000 * (s' - s) - P * (s' - s) - 1000000 ≤ 1000000 * (c s' - c s)

/-- An ideal clock with figure `P`: it never runs backwards and it keeps its
rate. -/
def IdealClock (c : Clock) (P : Int) : Prop :=
  NeverBackwards c ∧ RateWithin c P

/-- What the device reads: whole nanoseconds, the fraction dropped. -/
def shown (c : Clock) : Clock := fun s => c s / 1000000

/-- A clock figure is never negative, because no clock is better than exact. With
a negative figure, the least advance required over two nanoseconds of true time
would be larger than the greatest advance allowed. -/
theorem figure_nonneg (c : Clock) (P : Int) (h : IdealClock c P) : 0 ≤ P := by
  have r := h.2 0 2000000 (by decide)
  omega

/-- A shown clock never runs backwards. This is A1. -/
theorem shown_never_backwards (c : Clock) (h : NeverBackwards c) :
    NeverBackwards (shown c) := by
  intro a b hab
  have r := h a b hab
  show c a / 1000000 ≤ c b / 1000000
  omega

/-- A bound on a stretch `d`, multiplied by a clock figure `P`. -/
theorem scale_bound (P d w : Int) (hP : 0 ≤ P) (h : d ≤ 1001000 * w + 1001000) :
    P * d ≤ 1001000 * (P * w) + 1001000 * P := by
  have h1 : P * d ≤ P * (1001000 * w + 1001000) := Int.mul_le_mul_of_nonneg_left h hP
  have h2 : P * (1001000 * w + 1001000) = 1001000 * (P * w) + 1001000 * P := by
    rw [Int.mul_add, Int.mul_left_comm, Int.mul_comm P 1001000]
  omega

/-- Dropping the fractions of four readings alters the change of the offset by
less than 2 nanoseconds. All readings are in millionths of a nanosecond. -/
theorem floor_gap (ls ls' fs fs' : Int) :
    1000000 * ((ls' / 1000000 - fs' / 1000000) - (ls / 1000000 - fs / 1000000))
      ≤ (ls' - ls) - (fs' - fs) + 1999998 ∧
    1000000 * ((ls / 1000000 - fs / 1000000) - (ls' / 1000000 - fs' / 1000000))
      ≤ (fs' - fs) - (ls' - ls) + 1999998 := by
  constructor <;> omega

/-- A whole number of nanoseconds that is below 3 is at most 2. -/
theorem whole_step (X Y : Int) (h : 1000000 * X ≤ Y + 1999998) (hY : Y ≤ 999000) :
    X ≤ 2 := by
  omega

/-- The core step, on plain numbers. `d` is the true time that passed. `ls`,
`ls'` are the readings of the leader's ideal clock at the two instants and `fs`,
`fs'` those of the follower's, all in millionths of a nanosecond. The hypotheses
`hl1` to `hf2` are the two clock figures. -/
theorem drift_core (PL PF d ls ls' fs fs' : Int)
    (hPL : 0 ≤ PL) (hPF : 0 ≤ PF) (hsum : PL + PF ≤ 998) (hd : 0 ≤ d)
    (hfm : fs ≤ fs')
    (hl1 : 1000000 * (ls' - ls) ≤ 1000000 * d + PL * d + 1000000)
    (hl2 : 1000000 * d - PL * d - 1000000 ≤ 1000000 * (ls' - ls))
    (hf1 : 1000000 * (fs' - fs) ≤ 1000000 * d + PF * d + 1000000)
    (hf2 : 1000000 * d - PF * d - 1000000 ≤ 1000000 * (fs' - fs)) :
    1000000 * ((ls' / 1000000 - fs' / 1000000) - (ls / 1000000 - fs / 1000000))
        ≤ (PL + PF + 2) * (fs' / 1000000 - fs / 1000000) + 1000000 * 2 ∧
    1000000 * ((ls / 1000000 - fs / 1000000) - (ls' / 1000000 - fs' / 1000000))
        ≤ (PL + PF + 2) * (fs' / 1000000 - fs / 1000000) + 1000000 * 2 := by
  -- `w` is the time that passed on the follower's shown clock
  generalize hw : fs' / 1000000 - fs / 1000000 = w
  have hpfd : PF * d ≤ 998 * d := Int.mul_le_mul_of_nonneg_right (by omega) hd
  have hw0 : 0 ≤ w := by omega
  -- the true time is at most a little more than `w` nanoseconds
  have hdw : d ≤ 1001000 * w + 1001000 := by omega
  have hPLb := scale_bound PL d w hPL hdw
  have hPFb := scale_bound PF d w hPF hdw
  have hSw : (PL + PF) * w ≤ 998 * w := Int.mul_le_mul_of_nonneg_right hsum hw0
  have hSw' : (PL + PF) * w = PL * w + PF * w := Int.add_mul PL PF w
  have hRw : (PL + PF + 2) * w = PL * w + PF * w + 2 * w := by
    rw [Int.add_mul, Int.add_mul]
  have hplw : 0 ≤ PL * w := Int.mul_nonneg hPL hw0
  have hpfw : 0 ≤ PF * w := Int.mul_nonneg hPF hw0
  have fg := floor_gap ls ls' fs fs'
  rw [hRw]
  by_cases hc : PL + PF + 2 ≤ w
  · -- a long stretch: the ideal clocks moved apart by at most the allowance
    constructor <;> omega
  · -- a short stretch: the ideal clocks moved apart by less than a nanosecond,
    -- so the shown offset, a whole number, changed by at most 2
    have hY1 : (ls' - ls) - (fs' - fs) ≤ 999000 := by omega
    have hY2 : (fs' - fs) - (ls' - ls) ≤ 999000 := by omega
    have hX1 := whole_step _ _ fg.1 hY1
    have hX2 := whole_step _ _ fg.2 hY2
    constructor <;> omega

/-- **Theorem 26, the drift rule follows from the clock figures.** Two ideal
clocks that stay within `PL` and `PF` parts per million of true time, read in
whole nanoseconds, satisfy A3 with the allowance `PL + PF + 2`, over any
window. The two figures together may be at most 998. -/
theorem drift_from_clock_figures (l f : Clock) (PL PF : Int)
    (hPL : 0 ≤ PL) (hPF : 0 ≤ PF) (hsum : PL + PF ≤ 998)
    (hl : IdealClock l PL) (hf : IdealClock f PF) (a b : Int) :
    DriftPpm (shown l) (shown f) (PL + PF + 2) a b := by
  intro s s' _ hss _
  have h1 := hl.2 s s' hss
  have h2 := hf.2 s s' hss
  exact drift_core PL PF (s' - s) (l s) (l s') (f s) (f s') hPL hPF hsum (by omega)
    (hf.1 s s' hss) h1.1 h1.2 h2.1 h2.2

/-- **Theorem 27, the promise for clocks with stated figures.** The leader's
and the follower's clocks are ideal clocks with figures `PL` and `PF`, together
at most 998, read in whole nanoseconds. The stamps satisfy A2 and A4, and the
row's device time is within its own figure (A5). What the leader's clock showed
at the instant of the event then differs from the written leader time by at most
the written gap. Nothing is assumed about drift: the drift rule follows from the
two figures. -/
theorem written_row_is_honest_for_stated_clocks (l f : Clock) (PL PF : Int)
    (hPL : 0 ≤ PL) (hPF : 0 ≤ PF) (hsum : PL + PF ≤ 998)
    (hl : IdealClock l PL) (hf : IdealClock f PF)
    (a b s : Int) (has : a ≤ s) (hsb : s ≤ b)
    (x fig : Int) (hx1 : x - fig ≤ shown f s) (hx2 : shown f s ≤ x + fig)
    (bar : Int) (es : List Stamps) (hall : AllHonest (shown l) (shown f) a b es)
    (w : Written) (hw : writeRow bar (PL + PF + 2) fig x es = some w) :
    shown l s - w.leader ≤ w.gap ∧ w.leader - shown l s ≤ w.gap :=
  written_row_is_honest (shown l) (shown f)
    (shown_never_backwards l hl.1) (shown_never_backwards f hf.1)
    (PL + PF + 2) a b (by omega)
    (drift_from_clock_figures l f PL PF hPL hPF hsum hl hf a b)
    s has hsb x fig hx1 hx2 bar es hall w hw

/-! ## The model is not empty

A clock that gains 20 parts per million and one that loses 20 parts per million
are both ideal clocks with figure 20. Together they give the allowance 42. -/

/-- A clock that gains 20 parts per million: one extra unit every 50 000 units. -/
def gainingClock : Clock := fun s => s + s / 50000

/-- A clock that loses 20 parts per million: one unit dropped every 50 000 units. -/
def losingClock : Clock := fun s => s - s / 50000

theorem gaining_is_ideal : IdealClock gainingClock 20 := by
  constructor
  · intro a b hab
    show a + a / 50000 ≤ b + b / 50000
    omega
  · intro s s' hss
    show 1000000 * ((s' + s' / 50000) - (s + s / 50000))
           ≤ 1000000 * (s' - s) + 20 * (s' - s) + 1000000 ∧
         1000000 * (s' - s) - 20 * (s' - s) - 1000000
           ≤ 1000000 * ((s' + s' / 50000) - (s + s / 50000))
    constructor <;> omega

theorem losing_is_ideal : IdealClock losingClock 20 := by
  constructor
  · intro a b hab
    show a - a / 50000 ≤ b - b / 50000
    omega
  · intro s s' hss
    show 1000000 * ((s' - s' / 50000) - (s - s / 50000))
           ≤ 1000000 * (s' - s) + 20 * (s' - s) + 1000000 ∧
         1000000 * (s' - s) - 20 * (s' - s) - 1000000
           ≤ 1000000 * ((s' - s' / 50000) - (s - s / 50000))
    constructor <;> omega

/-- A leader that gains 20 and a follower that loses 20 parts per million satisfy
the drift rule with the allowance 20 + 20 + 2 = 42, over any window. -/
theorem example_allowance_42 (a b : Int) :
    DriftPpm (shown gainingClock) (shown losingClock) 42 a b :=
  drift_from_clock_figures gainingClock losingClock 20 20 (by omega) (by omega)
    (by omega) gaining_is_ideal losing_is_ideal a b

/-- The two clocks of the example do move apart: after one second of true time
(10^15 units), the leader's shown clock is 40 000 ns ahead. The drift rule is
therefore not satisfied trivially. -/
theorem example_clocks_move_apart :
    offset (shown gainingClock) (shown losingClock) 1000000000000000
      - offset (shown gainingClock) (shown losingClock) 0 = 40000 := by
  decide

/-! ## Clocks that keep their figures during a session only

Rule S13 speaks of "any part of a session". Nothing is known about a clock
before the session starts or after it ends. In this section, a clock therefore
keeps its figure from instant `a` to instant `b` only. -/

/-- The ideal clock `c` keeps the figure `P` from instant `a` to instant `b`:
between any two instants of that stretch it does not run backwards, and it
advances by the true time that passed, to within `P` parts per million of it and
one unit of rounding. Nothing is stated about other instants. -/
def IdealClockOn (c : Clock) (P a b : Int) : Prop :=
  ∀ s s' : Int, a ≤ s → s ≤ s' → s' ≤ b →
    c s ≤ c s' ∧
    1000000 * (c s' - c s) ≤ 1000000 * (s' - s) + P * (s' - s) + 1000000 ∧
    1000000 * (s' - s) - P * (s' - s) - 1000000 ≤ 1000000 * (c s' - c s)

/-- An ideal clock keeps its figure on every stretch. -/
theorem ideal_clock_on_any_window (c : Clock) (P : Int) (h : IdealClock c P) (a b : Int) :
    IdealClockOn c P a b := by
  intro s s' _ hss _
  exact ⟨h.1 s s' hss, (h.2 s s' hss).1, (h.2 s s' hss).2⟩

/-- The clock `c` from `a` to `b`, standing still before `a` and after `b`. It
is used inside proofs only. The theorems of parts 1 and 2 require a clock that
never runs backwards at any instant. A clock that is known from `a` to `b` only
is turned into such a clock here, without changing any reading from `a` to
`b`. -/
def heldOutside (c : Clock) (a b : Int) : Clock :=
  fun s => if s < a then c a else if b < s then c b else c s

theorem held_before (c : Clock) (a b s : Int) (h : s < a) : heldOutside c a b s = c a := by
  show (if s < a then c a else if b < s then c b else c s) = c a
  simp only [h, ite_true]

theorem held_after (c : Clock) (a b s : Int) (h1 : a ≤ s) (h2 : b < s) :
    heldOutside c a b s = c b := by
  have n : ¬ s < a := by omega
  show (if s < a then c a else if b < s then c b else c s) = c b
  simp only [n, h2, ite_true, ite_false]

/-- From `a` to `b` the held clock is the clock itself. -/
theorem held_inside (c : Clock) (a b s : Int) (h1 : a ≤ s) (h2 : s ≤ b) :
    heldOutside c a b s = c s := by
  have n1 : ¬ s < a := by omega
  have n2 : ¬ b < s := by omega
  show (if s < a then c a else if b < s then c b else c s) = c s
  simp only [n1, n2, ite_false]

/-- The same for the reading in whole nanoseconds. -/
theorem shown_held_inside (c : Clock) (a b s : Int) (h1 : a ≤ s) (h2 : s ≤ b) :
    shown (heldOutside c a b) s = shown c s := by
  show heldOutside c a b s / 1000000 = c s / 1000000
  rw [held_inside c a b s h1 h2]

/-- A clock that does not run backwards from `a` to `b`, held still outside,
never runs backwards at all. This is A1. -/
theorem held_never_backwards (c : Clock) (P a b : Int) (hab : a ≤ b)
    (h : IdealClockOn c P a b) : NeverBackwards (heldOutside c a b) := by
  intro u v huv
  by_cases hu1 : u < a
  · rw [held_before c a b u hu1]
    by_cases hv1 : v < a
    · rw [held_before c a b v hv1]
      exact Int.le_refl _
    · by_cases hv2 : b < v
      · rw [held_after c a b v (by omega) hv2]
        exact (h a b (Int.le_refl a) hab (Int.le_refl b)).1
      · rw [held_inside c a b v (by omega) (by omega)]
        exact (h a v (Int.le_refl a) (by omega) (by omega)).1
  · by_cases hu2 : b < u
    · rw [held_after c a b u (by omega) hu2, held_after c a b v (by omega) (by omega)]
      exact Int.le_refl _
    · rw [held_inside c a b u (by omega) (by omega)]
      by_cases hv2 : b < v
      · rw [held_after c a b v (by omega) hv2]
        exact (h u b (by omega) (by omega) (Int.le_refl b)).1
      · rw [held_inside c a b v (by omega) (by omega)]
        exact (h u v (by omega) huv (by omega)).1

/-- Theorem 26 for clocks that keep their figures from `a` to `b` only: read in
whole nanoseconds, they satisfy A3 on that stretch, with the allowance
`PL + PF + 2`. -/
theorem drift_held (l f : Clock) (PL PF : Int)
    (hPL : 0 ≤ PL) (hPF : 0 ≤ PF) (hsum : PL + PF ≤ 998) (a b : Int)
    (hl : IdealClockOn l PL a b) (hf : IdealClockOn f PF a b) :
    DriftPpm (shown (heldOutside l a b)) (shown (heldOutside f a b)) (PL + PF + 2) a b := by
  intro s s' has hss hsb
  have h1 := hl s s' has hss hsb
  have h2 := hf s s' has hss hsb
  have e1 := held_inside l a b s has (by omega)
  have e2 := held_inside l a b s' (by omega) hsb
  have e3 := held_inside f a b s has (by omega)
  have e4 := held_inside f a b s' (by omega) hsb
  have core := drift_core PL PF (s' - s) (heldOutside l a b s) (heldOutside l a b s')
    (heldOutside f a b s) (heldOutside f a b s') hPL hPF hsum (by omega)
    (by rw [e3, e4]; exact h2.1) (by rw [e1, e2]; exact h1.2.1) (by rw [e1, e2]; exact h1.2.2)
    (by rw [e3, e4]; exact h2.2.1) (by rw [e3, e4]; exact h2.2.2)
  exact core

end MutualSync

#print axioms MutualSync.figure_nonneg
#print axioms MutualSync.shown_never_backwards
#print axioms MutualSync.scale_bound
#print axioms MutualSync.floor_gap
#print axioms MutualSync.whole_step
#print axioms MutualSync.drift_core
#print axioms MutualSync.drift_from_clock_figures
#print axioms MutualSync.written_row_is_honest_for_stated_clocks
#print axioms MutualSync.gaining_is_ideal
#print axioms MutualSync.losing_is_ideal
#print axioms MutualSync.example_allowance_42
#print axioms MutualSync.example_clocks_move_apart
#print axioms MutualSync.ideal_clock_on_any_window
#print axioms MutualSync.held_before
#print axioms MutualSync.held_after
#print axioms MutualSync.held_inside
#print axioms MutualSync.shown_held_inside
#print axioms MutualSync.held_never_backwards
#print axioms MutualSync.drift_held
