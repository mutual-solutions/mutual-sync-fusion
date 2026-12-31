/-
  mutual Sync, part 2: the numbers that are written in a recording.

  Plain summary
  -------------
  `MutualSyncBound.lean` proves the rule for one exchange: the true offset between
  two clocks lies in an interval, however long the messages travelled.

  This file proves the arithmetic that the standard prescribes for a row of a
  recording, with the rounding exactly as it is written there:

      D(w)    = R * w / 1 000 000, rounded down, plus 2
      upper   = (t2 - t1) + D(|x - t1| + f)        for each exchange
      lower   = (t3 - t4) - D(|x - t4| + f)        for each exchange
      HI      = the smallest upper,  LO = the largest lower
      leader  = x + (LO + HI) / 2, rounded down
      gap     = (HI - LO) / 2, rounded up, plus f
      mark    = inside if gap <= bar, outside if not, unknown if LO > HI

  x is the time the follower wrote for the row, on its own clock. f is the
  "own figure" of the stream: how far a written time can be from what the
  device's clock really showed at the event. R is the drift allowance in parts
  per million. All numbers are whole nanoseconds.

  What is proved
  --------------
  1. What the leader's clock showed at the instant of the event differs from
     the written leader time by at most the written gap. (`written_row_is_honest`)
  2. A row marked "inside" is within the bar. (`inside_row_is_within_bar`)
  3. While conditions A1 to A5 hold, the result is never "unknown" for a list
     of exchanges that is not empty. The mark "unknown" for such a list
     therefore means that a condition was violated. (`never_unknown_while_honest`)
  4. Two rows that describe the same instant have leader times that differ by
     at most the sum of their gaps. This is the pass rule of the test with the
     light clock. (`same_instant_rows_agree`, `difference_of_rows`)
  5. Item 1 also holds for an estimate that comes from a finer method.
     (`written_fine_row_is_honest`)
  6. Inside the limits of the standard, the one large product fits in a signed
     64-bit number, and the drift can also be computed without it.
     (`product_fits`, `driftFor_split`) Part 6 bounds the other numbers of a row
     (`MutualSyncLimits.lean`, Theorem 33).
  7. Rows of one stream keep their order: a later device time never gets an
     earlier leader time, for rows with the same own figure. (`rows_keep_order`)

  What is assumed, and therefore NOT proved here
  ----------------------------------------------
  A1  Neither clock ever runs backwards.
  A2  Each stamp errs on the safe side (see part 1).
  A3  The offset between the two clocks changes by at most R parts per million of
      the time that passes on the follower's clock, plus 2 units. The 2 units
      cover the rounding of two clocks that show whole numbers. That this follows
      from the clock figures of the two clocks is proved in part 4
      (`MutualSyncClocks.lean`, Theorem 26). In this file it is an assumption.
  A4  The stamps of an exchange belong together and come from the two devices.
  A5  The written time x is within f of what the follower's clock showed at the
      instant of the event.

  Checked with Lean 4, core library only (no Mathlib). Compile part 1 first:
      lean -o MutualSyncBound.olean MutualSyncBound.lean
      LEAN_PATH=. lean MutualSyncRecord.lean
  Lean prints one line for each `#print axioms` at the end, and nothing else.
-/
import MutualSyncBound

namespace MutualSync

/-! ## Small tools -/

/-- Distance between two readings of one clock. -/
def dist (a b : Int) : Int := if a ≤ b then b - a else a - b

theorem dist_of_le {a b : Int} (h : a ≤ b) : dist a b = b - a := by
  unfold dist
  split <;> omega

theorem dist_of_ge {a b : Int} (h : b ≤ a) : dist a b = a - b := by
  unfold dist
  split <;> omega

/-- D(w). How much the offset can have changed while `w` units passed on the
follower's clock: `R` parts per million of `w`, rounded down, plus 2 units for the
rounding of the two clocks. -/
def driftFor (R w : Int) : Int := R * w / 1000000 + 2

/-- A longer stretch never gives a smaller drift. -/
theorem driftFor_mono (R w w' : Int) (hR : 0 ≤ R) (h : w ≤ w') :
    driftFor R w ≤ driftFor R w' := by
  have hm : R * w ≤ R * w' := Int.mul_le_mul_of_nonneg_left h hR
  unfold driftFor
  omega

/-- A3 in the form the standard uses: `R` parts per million of the follower's
time, plus 2 units. -/
abbrev DriftPpm (L F : Clock) (R a b : Int) : Prop :=
  DriftRateAtMost L F R 1000000 2 a b

/-- Between two instants of the window, the offset changes by at most `D(w)`, where
`w` is the time that passed on the follower's clock. -/
theorem drift_step (L F : Clock) (R a b : Int) (hrate : DriftPpm L F R a b)
    (s s' : Int) (has : a ≤ s) (hss : s ≤ s') (hsb : s' ≤ b) :
    offset L F s' - offset L F s ≤ driftFor R (F s' - F s) ∧
    offset L F s - offset L F s' ≤ driftFor R (F s' - F s) := by
  have r := hrate s s' has hss hsb
  unfold driftFor
  constructor <;> omega

/-! ## One exchange, one row -/

/-- Upper end for a row written as `x`, in a stream with own figure `f`: the upper
end of the exchange, plus the drift for the time between the stamp `t1` and the
row. -/
def Stamps.upperAt (e : Stamps) (R f x : Int) : Int :=
  e.hi + driftFor R (dist x e.t1 + f)

/-- Lower end for the same row: the lower end of the exchange, less the drift for
the time between the stamp `t4` and the row. -/
def Stamps.lowerAt (e : Stamps) (R f x : Int) : Int :=
  e.lo - driftFor R (dist x e.t4 + f)

/-- Theorem 14. At the instant of the event, the true offset is at most the upper
end. The message from the follower to the leader gives this end. -/
theorem upper_at_row (L F : Clock) (hL : NeverBackwards L) (hF : NeverBackwards F)
    (e : Stamps) (s1 s2 s3 s4 : Int) (h : Honest L F e s1 s2 s3 s4)
    (R a b : Int) (hR : 0 ≤ R) (hrate : DriftPpm L F R a b)
    (ha1 : a ≤ s1) (h1b : s1 ≤ b)
    (s : Int) (has : a ≤ s) (hsb : s ≤ b)
    (x f : Int) (hx1 : x - f ≤ F s) (hx2 : F s ≤ x + f) :
    offset L F s ≤ e.upperAt R f x := by
  have up := upper_end L F hL e s1 s2 s3 s4 h
  have hw : dist (F s) (F s1) ≤ dist x e.t1 + f := by
    rw [h.read1]
    unfold dist
    split <;> split <;> omega
  have hm := driftFor_mono R _ _ hR hw
  unfold Stamps.upperAt
  cases Int.le_total s s1 with
  | inl hle =>
    have hmono := hF s s1 hle
    have st := (drift_step L F R a b hrate s s1 has hle h1b).2
    rw [dist_of_le hmono] at hm
    omega
  | inr hge =>
    have hmono := hF s1 s hge
    have st := (drift_step L F R a b hrate s1 s ha1 hge hsb).1
    rw [dist_of_ge hmono] at hm
    omega

/-- Theorem 15. At the instant of the event, the true offset is at least the lower
end. The message from the leader to the follower gives this end. -/
theorem lower_at_row (L F : Clock) (hL : NeverBackwards L) (hF : NeverBackwards F)
    (e : Stamps) (s1 s2 s3 s4 : Int) (h : Honest L F e s1 s2 s3 s4)
    (R a b : Int) (hR : 0 ≤ R) (hrate : DriftPpm L F R a b)
    (ha4 : a ≤ s4) (h4b : s4 ≤ b)
    (s : Int) (has : a ≤ s) (hsb : s ≤ b)
    (x f : Int) (hx1 : x - f ≤ F s) (hx2 : F s ≤ x + f) :
    e.lowerAt R f x ≤ offset L F s := by
  have low := lower_end L F hL e s1 s2 s3 s4 h
  have hw : dist (F s) (F s4) ≤ dist x e.t4 + f := by
    rw [h.read4]
    unfold dist
    split <;> split <;> omega
  have hm := driftFor_mono R _ _ hR hw
  unfold Stamps.lowerAt
  cases Int.le_total s s4 with
  | inl hle =>
    have hmono := hF s s4 hle
    have st := (drift_step L F R a b hrate s s4 has hle h4b).1
    rw [dist_of_le hmono] at hm
    omega
  | inr hge =>
    have hmono := hF s4 s hge
    have st := (drift_step L F R a b hrate s4 s ha4 hge hsb).2
    rw [dist_of_ge hmono] at hm
    omega

/-! ## Many exchanges, one row -/

/-- The stamps of `e` were read at some instants as conditions A2 and A4 require, and
the instants of `t1` and `t4` lie inside the window. -/
def HonestIn (L F : Clock) (a b : Int) (e : Stamps) : Prop :=
  ∃ s1 s2 s3 s4 : Int, Honest L F e s1 s2 s3 s4 ∧ a ≤ s1 ∧ s1 ≤ b ∧ a ≤ s4 ∧ s4 ≤ b

/-- Every exchange of the list satisfies `HonestIn`. -/
def AllHonest (L F : Clock) (a b : Int) : List Stamps → Prop
  | [] => True
  | e :: es => HonestIn L F a b e ∧ AllHonest L F a b es

/-- Go through the exchanges and keep the highest lower end and the lowest upper
end seen so far. -/
def tighten (R f x : Int) : Int → Int → List Stamps → Int × Int
  | lo, hi, [] => (lo, hi)
  | lo, hi, e :: es =>
    tighten R f x
      (if lo ≤ e.lowerAt R f x then e.lowerAt R f x else lo)
      (if e.upperAt R f x ≤ hi then e.upperAt R f x else hi) es

/-- The interval `(LO, HI)` for a row. There is none without an exchange. -/
def rowInterval (R f x : Int) : List Stamps → Option (Int × Int)
  | [] => none
  | e :: es => some (tighten R f x (e.lowerAt R f x) (e.upperAt R f x) es)

theorem tighten_sound (L F : Clock) (hL : NeverBackwards L) (hF : NeverBackwards F)
    (R a b : Int) (hR : 0 ≤ R) (hrate : DriftPpm L F R a b)
    (s : Int) (has : a ≤ s) (hsb : s ≤ b)
    (x f : Int) (hx1 : x - f ≤ F s) (hx2 : F s ≤ x + f) :
    ∀ (es : List Stamps) (lo hi : Int), AllHonest L F a b es →
      lo ≤ offset L F s → offset L F s ≤ hi →
      (tighten R f x lo hi es).1 ≤ offset L F s ∧
      offset L F s ≤ (tighten R f x lo hi es).2 := by
  intro es
  induction es with
  | nil =>
    intro lo hi _ hlo hhi
    exact ⟨hlo, hhi⟩
  | cons e es ih =>
    intro lo hi hall hlo hhi
    obtain ⟨⟨s1, s2, s3, s4, hh, ha1, h1b, ha4, h4b⟩, hrest⟩ := hall
    have up := upper_at_row L F hL hF e s1 s2 s3 s4 hh R a b hR hrate ha1 h1b
      s has hsb x f hx1 hx2
    have low := lower_at_row L F hL hF e s1 s2 s3 s4 hh R a b hR hrate ha4 h4b
      s has hsb x f hx1 hx2
    show (tighten R f x
        (if lo ≤ e.lowerAt R f x then e.lowerAt R f x else lo)
        (if e.upperAt R f x ≤ hi then e.upperAt R f x else hi) es).1 ≤ offset L F s ∧
      offset L F s ≤ (tighten R f x
        (if lo ≤ e.lowerAt R f x then e.lowerAt R f x else lo)
        (if e.upperAt R f x ≤ hi then e.upperAt R f x else hi) es).2
    apply ih _ _ hrest
    · split <;> assumption
    · split <;> assumption

/-- Theorem 16, the interval of a row. With any number of exchanges, before and
after the row, the true offset at the event lies between `LO` and `HI`. -/
theorem row_interval_sound (L F : Clock) (hL : NeverBackwards L) (hF : NeverBackwards F)
    (R a b : Int) (hR : 0 ≤ R) (hrate : DriftPpm L F R a b)
    (s : Int) (has : a ≤ s) (hsb : s ≤ b)
    (x f : Int) (hx1 : x - f ≤ F s) (hx2 : F s ≤ x + f)
    (es : List Stamps) (hall : AllHonest L F a b es)
    (lo hi : Int) (hrow : rowInterval R f x es = some (lo, hi)) :
    lo ≤ offset L F s ∧ offset L F s ≤ hi := by
  cases es with
  | nil => simp [rowInterval] at hrow
  | cons e es =>
    obtain ⟨⟨s1, s2, s3, s4, hh, ha1, h1b, ha4, h4b⟩, hrest⟩ := hall
    have up := upper_at_row L F hL hF e s1 s2 s3 s4 hh R a b hR hrate ha1 h1b
      s has hsb x f hx1 hx2
    have low := lower_at_row L F hL hF e s1 s2 s3 s4 hh R a b hR hrate ha4 h4b
      s has hsb x f hx1 hx2
    have t := tighten_sound L F hL hF R a b hR hrate s has hsb x f hx1 hx2 es
      (e.lowerAt R f x) (e.upperAt R f x) hrest low up
    simp only [rowInterval, Option.some.injEq] at hrow
    rw [hrow] at t
    exact t

/-! ## What is written -/

/-- What a row carries: the leader time, the gap, and whether the gap is within
the bar. -/
structure Written where
  leader : Int
  gap : Int
  inside : Bool
deriving DecidableEq, Repr

/-- The row as the standard writes it. `none` stands for the mark "unknown". -/
def writeRow (bar R f x : Int) (es : List Stamps) : Option Written :=
  match rowInterval R f x es with
  | none => none
  | some (lo, hi) =>
    if lo ≤ hi then
      some { leader := x + (lo + hi) / 2
             gap := (hi - lo + 1) / 2 + f
             inside := decide ((hi - lo + 1) / 2 + f ≤ bar) }
    else none

/-- Theorem 17, the written row satisfies the promise. `L s` is what the leader's
clock showed at the instant of the event. It differs from the written leader time by
at most the written gap. Rounding and the own figure `f` are included. -/
theorem written_row_is_honest (L F : Clock) (hL : NeverBackwards L) (hF : NeverBackwards F)
    (R a b : Int) (hR : 0 ≤ R) (hrate : DriftPpm L F R a b)
    (s : Int) (has : a ≤ s) (hsb : s ≤ b)
    (x f : Int) (hx1 : x - f ≤ F s) (hx2 : F s ≤ x + f)
    (bar : Int) (es : List Stamps) (hall : AllHonest L F a b es)
    (w : Written) (hw : writeRow bar R f x es = some w) :
    L s - w.leader ≤ w.gap ∧ w.leader - L s ≤ w.gap := by
  unfold writeRow at hw
  cases hrow : rowInterval R f x es with
  | none => rw [hrow] at hw; simp at hw
  | some p =>
    obtain ⟨lo, hi⟩ := p
    rw [hrow] at hw
    have i := row_interval_sound L F hL hF R a b hR hrate s has hsb x f hx1 hx2
      es hall lo hi hrow
    simp only [offset] at i
    by_cases hle : lo ≤ hi
    · simp only [hle, ite_true, Option.some.injEq] at hw
      subst hw
      show L s - (x + (lo + hi) / 2) ≤ (hi - lo + 1) / 2 + f ∧
        (x + (lo + hi) / 2) - L s ≤ (hi - lo + 1) / 2 + f
      omega
    · simp only [hle, ite_false] at hw
      simp at hw

/-- Theorem 18. A row marked "inside" is within the bar: what the leader's clock
showed at the instant of the event differs from the written leader time by at most
the bar. -/
theorem inside_row_is_within_bar (L F : Clock) (hL : NeverBackwards L) (hF : NeverBackwards F)
    (R a b : Int) (hR : 0 ≤ R) (hrate : DriftPpm L F R a b)
    (s : Int) (has : a ≤ s) (hsb : s ≤ b)
    (x f : Int) (hx1 : x - f ≤ F s) (hx2 : F s ≤ x + f)
    (bar : Int) (es : List Stamps) (hall : AllHonest L F a b es)
    (w : Written) (hw : writeRow bar R f x es = some w) (hin : w.inside = true) :
    L s - w.leader ≤ bar ∧ w.leader - L s ≤ bar := by
  have honest := written_row_is_honest L F hL hF R a b hR hrate s has hsb x f hx1 hx2
    bar es hall w hw
  have hgap : w.gap ≤ bar := by
    unfold writeRow at hw
    cases hrow : rowInterval R f x es with
    | none => rw [hrow] at hw; simp at hw
    | some p =>
      obtain ⟨lo, hi⟩ := p
      rw [hrow] at hw
      by_cases hle : lo ≤ hi
      · simp only [hle, ite_true, Option.some.injEq] at hw
        subst hw
        exact of_decide_eq_true hin
      · simp only [hle, ite_false] at hw
        simp at hw
  omega

/-- Theorem 19, no "unknown" while the conditions hold. If there is at least one
exchange and A1 to A5 hold, a row is written. The mark "unknown" for a list that is
not empty therefore means that a condition was violated. This is Theorem 12 for the
arithmetic of the standard. -/
theorem never_unknown_while_honest (L F : Clock) (hL : NeverBackwards L)
    (hF : NeverBackwards F)
    (R a b : Int) (hR : 0 ≤ R) (hrate : DriftPpm L F R a b)
    (s : Int) (has : a ≤ s) (hsb : s ≤ b)
    (x f : Int) (hx1 : x - f ≤ F s) (hx2 : F s ≤ x + f)
    (bar : Int) (e : Stamps) (es : List Stamps) (hall : AllHonest L F a b (e :: es)) :
    writeRow bar R f x (e :: es) ≠ none := by
  intro hnone
  unfold writeRow at hnone
  cases hrow : rowInterval R f x (e :: es) with
  | none => simp [rowInterval] at hrow
  | some p =>
    obtain ⟨lo, hi⟩ := p
    rw [hrow] at hnone
    have i := row_interval_sound L F hL hF R a b hR hrate s has hsb x f hx1 hx2
      (e :: es) hall lo hi hrow
    have hle : lo ≤ hi := by omega
    simp only [hle, ite_true] at hnone
    simp at hnone

/-- Theorem 20, two rows of the same instant. Two devices stamp the same instant,
for example the same flash of light. If both rows satisfy the promise, their written
leader times differ by at most the sum of the two gaps. This is the pass rule of the
test with the light clock. -/
theorem same_instant_rows_agree (leaderClock : Int) (wa wb : Written)
    (ha : leaderClock - wa.leader ≤ wa.gap ∧ wa.leader - leaderClock ≤ wa.gap)
    (hb : leaderClock - wb.leader ≤ wb.gap ∧ wb.leader - leaderClock ≤ wb.gap) :
    wa.leader - wb.leader ≤ wa.gap + wb.gap ∧
    wb.leader - wa.leader ≤ wa.gap + wb.gap := by
  omega

/-- Theorem 21, the time between two rows. If both rows satisfy the promise, the
time between the two events, measured on the leader's clock, differs from the
difference of the two written leader times by at most the sum of the two gaps. -/
theorem difference_of_rows (la lb : Int) (wa wb : Written)
    (ha : la - wa.leader ≤ wa.gap ∧ wa.leader - la ≤ wa.gap)
    (hb : lb - wb.leader ≤ wb.gap ∧ wb.leader - lb ≤ wb.gap) :
    (lb - la) - (wb.leader - wa.leader) ≤ wa.gap + wb.gap ∧
    (wb.leader - wa.leader) - (lb - la) ≤ wa.gap + wb.gap := by
  omega

/-! ## An estimate from a finer method -/

/-- The row with an estimate `g` of the offset that comes from a finer method.
The estimate is used only if it lies inside the interval. The gap is then the
distance from `g` to the farther end, plus `f`. Outside the interval there is no
row: the caller falls back to `writeRow`. -/
def writeRowFine (bar R f x g : Int) (es : List Stamps) : Option Written :=
  match rowInterval R f x es with
  | none => none
  | some (lo, hi) =>
    if lo ≤ g ∧ g ≤ hi then
      some { leader := x + g
             gap := (if hi - g ≤ g - lo then g - lo else hi - g) + f
             inside := decide ((if hi - g ≤ g - lo then g - lo else hi - g) + f ≤ bar) }
    else none

/-- Theorem 22, the row with a finer estimate satisfies the promise too. -/
theorem written_fine_row_is_honest (L F : Clock) (hL : NeverBackwards L)
    (hF : NeverBackwards F)
    (R a b : Int) (hR : 0 ≤ R) (hrate : DriftPpm L F R a b)
    (s : Int) (has : a ≤ s) (hsb : s ≤ b)
    (x f : Int) (hx1 : x - f ≤ F s) (hx2 : F s ≤ x + f)
    (bar g : Int) (es : List Stamps) (hall : AllHonest L F a b es)
    (w : Written) (hw : writeRowFine bar R f x g es = some w) :
    L s - w.leader ≤ w.gap ∧ w.leader - L s ≤ w.gap := by
  unfold writeRowFine at hw
  cases hrow : rowInterval R f x es with
  | none => rw [hrow] at hw; simp at hw
  | some p =>
    obtain ⟨lo, hi⟩ := p
    rw [hrow] at hw
    have i := row_interval_sound L F hL hF R a b hR hrate s has hsb x f hx1 hx2
      es hall lo hi hrow
    simp only [offset] at i
    by_cases hin : lo ≤ g ∧ g ≤ hi
    · simp only [hin, and_self, ite_true, Option.some.injEq] at hw
      subst hw
      show L s - (x + g) ≤ (if hi - g ≤ g - lo then g - lo else hi - g) + f ∧
        (x + g) - L s ≤ (if hi - g ≤ g - lo then g - lo else hi - g) + f
      split <;> omega
    · simp only [hin, ite_false] at hw
      simp at hw

/-! ## For programs with 64-bit numbers

The definitions above use whole numbers of any size, whereas a program in a device
uses 64-bit numbers. The only product, the one in the drift, could be too large for
them. Two facts make it safe. -/

/-- **Theorem 23. The drift can be computed without the large product.**
Split the stretch `w` into whole milliseconds and the rest. The result is the
same number as in the definition. A program that computes it this way never
multiplies the allowance by the whole stretch. -/
theorem driftFor_split (R w : Int) :
    driftFor R w = R * (w / 1000000) + R * (w % 1000000) / 1000000 + 2 := by
  unfold driftFor
  have hw : 1000000 * (w / 1000000) + w % 1000000 = w := by omega
  have h : R * w = R * (w % 1000000) + 1000000 * (R * (w / 1000000)) := by
    calc R * w = R * (1000000 * (w / 1000000) + w % 1000000) := by rw [hw]
      _ = R * (1000000 * (w / 1000000)) + R * (w % 1000000) := Int.mul_add _ _ _
      _ = R * (w % 1000000) + R * (1000000 * (w / 1000000)) := Int.add_comm _ _
      _ = R * (w % 1000000) + 1000000 * (R * (w / 1000000)) := by
            rw [Int.mul_left_comm R 1000000 (w / 1000000)]
  rw [h, Int.add_mul_ediv_left _ _ (by decide : (1000000 : Int) ≠ 0)]
  omega

/-- **Theorem 24. Inside the limits of version 0.1 the large product fits.**
The limits are an allowance of at most 1000 parts per million, times below 2^52
nanoseconds, and an own figure below 2^32 nanoseconds. The product of the
allowance and the stretch is then below 2^63, which is the largest value of a
signed 64-bit number plus one. Therefore even a program that does form the product
cannot overflow. -/
theorem product_fits (R x t f : Int) (hR0 : 0 ≤ R) (hR : R ≤ 1000)
    (hx0 : 0 ≤ x) (hx : x < 4503599627370496) (ht0 : 0 ≤ t) (ht : t < 4503599627370496)
    (hf0 : 0 ≤ f) (hf : f < 4294967296) :
    0 ≤ R * (dist x t + f) ∧ R * (dist x t + f) < 9223372036854775808 := by
  have hd0 : 0 ≤ dist x t := by unfold dist; split <;> omega
  have hd : dist x t < 4503599627370496 := by unfold dist; split <;> omega
  have hw0 : 0 ≤ dist x t + f := by omega
  have h1 : R * (dist x t + f) ≤ 1000 * (dist x t + f) :=
    Int.mul_le_mul_of_nonneg_right hR hw0
  have h0 : 0 ≤ R * (dist x t + f) := Int.mul_nonneg hR0 hw0
  exact ⟨h0, by omega⟩

/-! ## The order of rows in a stream

Consider two rows of one stream, with the same own figure and the same list of
exchanges. If the second was stamped later on the follower's clock, its leader
time is not earlier. No assumption about clocks or stamps is needed, because this
is a fact about the arithmetic alone. -/

/-- Moving a row by `x' - x` changes its distance to a stamp by at most that much. -/
theorem dist_shift (x x' t : Int) (h : x ≤ x') :
    dist x' t ≤ dist x t + (x' - x) ∧ dist x t ≤ dist x' t + (x' - x) := by
  unfold dist
  constructor <;> (split <;> split <;> omega)

/-- With an allowance of at most a million parts per million, a stretch that is
longer by `d` gives a drift that is larger by at most `d`. -/
theorem driftFor_shift (R w w' d : Int) (hR0 : 0 ≤ R) (hR : R ≤ 1000000)
    (hd : 0 ≤ d) (hw : w' ≤ w + d) :
    driftFor R w' ≤ driftFor R w + d := by
  have h1 : R * w' ≤ R * (w + d) := Int.mul_le_mul_of_nonneg_left hw hR0
  have h2 : R * (w + d) = R * w + R * d := Int.mul_add R w d
  have h3 : R * d ≤ 1000000 * d := Int.mul_le_mul_of_nonneg_right hR hd
  unfold driftFor
  omega

/-- The upper end of one exchange falls by at most `x' - x` from one row to a later one. -/
theorem upperAt_shift (e : Stamps) (R f x x' : Int) (hR0 : 0 ≤ R) (hR : R ≤ 1000000)
    (h : x ≤ x') :
    e.upperAt R f x - (x' - x) ≤ e.upperAt R f x' := by
  have hd := (dist_shift x x' e.t1 h).2
  have hs := driftFor_shift R (dist x' e.t1 + f) (dist x e.t1 + f) (x' - x) hR0 hR
    (by omega) (by omega)
  unfold Stamps.upperAt
  omega

/-- The lower end of one exchange falls by at most `x' - x` from one row to a later one. -/
theorem lowerAt_shift (e : Stamps) (R f x x' : Int) (hR0 : 0 ≤ R) (hR : R ≤ 1000000)
    (h : x ≤ x') :
    e.lowerAt R f x - (x' - x) ≤ e.lowerAt R f x' := by
  have hd := (dist_shift x x' e.t4 h).1
  have hs := driftFor_shift R (dist x e.t4 + f) (dist x' e.t4 + f) (x' - x) hR0 hR
    (by omega) (by omega)
  unfold Stamps.lowerAt
  omega

theorem tighten_shift (R f x x' : Int) (hR0 : 0 ≤ R) (hR : R ≤ 1000000) (h : x ≤ x') :
    ∀ (es : List Stamps) (lo hi lo' hi' : Int),
      lo - (x' - x) ≤ lo' → hi - (x' - x) ≤ hi' →
      (tighten R f x lo hi es).1 - (x' - x) ≤ (tighten R f x' lo' hi' es).1 ∧
      (tighten R f x lo hi es).2 - (x' - x) ≤ (tighten R f x' lo' hi' es).2 := by
  intro es
  induction es with
  | nil =>
    intro lo hi lo' hi' h1 h2
    exact ⟨h1, h2⟩
  | cons e es ih =>
    intro lo hi lo' hi' h1 h2
    have u := upperAt_shift e R f x x' hR0 hR h
    have l := lowerAt_shift e R f x x' hR0 hR h
    show (tighten R f x
        (if lo ≤ e.lowerAt R f x then e.lowerAt R f x else lo)
        (if e.upperAt R f x ≤ hi then e.upperAt R f x else hi) es).1 - (x' - x) ≤
      (tighten R f x'
        (if lo' ≤ e.lowerAt R f x' then e.lowerAt R f x' else lo')
        (if e.upperAt R f x' ≤ hi' then e.upperAt R f x' else hi') es).1 ∧
      (tighten R f x
        (if lo ≤ e.lowerAt R f x then e.lowerAt R f x else lo)
        (if e.upperAt R f x ≤ hi then e.upperAt R f x else hi) es).2 - (x' - x) ≤
      (tighten R f x'
        (if lo' ≤ e.lowerAt R f x' then e.lowerAt R f x' else lo')
        (if e.upperAt R f x' ≤ hi' then e.upperAt R f x' else hi') es).2
    apply ih
    · split <;> split <;> omega
    · split <;> split <;> omega

/-- Both ends of the interval of a row fall by at most `x' - x` from one row to a
later one. -/
theorem rowInterval_shift (R f x x' : Int) (hR0 : 0 ≤ R) (hR : R ≤ 1000000) (h : x ≤ x')
    (es : List Stamps) (lo hi lo' hi' : Int)
    (hrow : rowInterval R f x es = some (lo, hi))
    (hrow' : rowInterval R f x' es = some (lo', hi')) :
    lo - (x' - x) ≤ lo' ∧ hi - (x' - x) ≤ hi' := by
  cases es with
  | nil => simp [rowInterval] at hrow
  | cons e es =>
    have u := upperAt_shift e R f x x' hR0 hR h
    have l := lowerAt_shift e R f x x' hR0 hR h
    have t := tighten_shift R f x x' hR0 hR h es _ _ _ _ l u
    simp only [rowInterval, Option.some.injEq] at hrow hrow'
    rw [hrow, hrow'] at t
    exact t

/-- **Theorem 25, rows keep their order.** Two rows of one stream are written with
the same own figure from the same exchanges. If the second has the later device
time, its leader time is not earlier than that of the first. This holds for an
allowance of up to 1 000 000 parts per million; the standard permits 1000. -/
theorem rows_keep_order (bar R f x x' : Int) (hR0 : 0 ≤ R) (hR : R ≤ 1000000)
    (h : x ≤ x') (es : List Stamps) (w w' : Written)
    (hw : writeRow bar R f x es = some w) (hw' : writeRow bar R f x' es = some w') :
    w.leader ≤ w'.leader := by
  unfold writeRow at hw hw'
  cases hrow : rowInterval R f x es with
  | none => rw [hrow] at hw; simp at hw
  | some p =>
    cases hrow' : rowInterval R f x' es with
    | none => rw [hrow'] at hw'; simp at hw'
    | some p' =>
      obtain ⟨lo, hi⟩ := p
      obtain ⟨lo', hi'⟩ := p'
      rw [hrow] at hw
      rw [hrow'] at hw'
      have t := rowInterval_shift R f x x' hR0 hR h es lo hi lo' hi' hrow hrow'
      by_cases hle : lo ≤ hi
      · by_cases hle' : lo' ≤ hi'
        · simp only [hle, ite_true, Option.some.injEq] at hw
          simp only [hle', ite_true, Option.some.injEq] at hw'
          subst hw
          subst hw'
          show x + (lo + hi) / 2 ≤ x' + (lo' + hi') / 2
          omega
        · simp only [hle', ite_false] at hw'
          simp at hw'
      · simp only [hle, ite_false] at hw
        simp at hw

/-! ## The worked example of the standard, in nanoseconds

The follower sends at 10 000.0 ms on its own clock. The leader receives at
25 000.3 ms and answers at 25 000.5 ms. The follower receives the answer at
10 000.6 ms. An image is stamped 11 000.6 ms on the follower's clock. Each clock
has a figure of 20 parts per million, so the allowance is 20 + 20 + 2 = 42. The
bar is 1 ms. -/

def workedNs : Stamps := ⟨10000000000, 25000300000, 25000500000, 10000600000⟩

/-- With an own figure of 0: leader time 26 000.700 012 ms, gap 0.242 015 ms. -/
example : writeRow 1000000 42 0 11000600000 [workedNs] =
    some ⟨26000700012, 242015, true⟩ := by decide

/-- With an own figure of 0.08 ms: the same leader time, gap 0.322 018 ms. -/
example : writeRow 1000000 42 80000 11000600000 [workedNs] =
    some ⟨26000700012, 322018, true⟩ := by decide

/-- Without an exchange there is no row, and the mark is "unknown". -/
example : writeRow 1000000 42 0 11000600000 [] = none := by decide

/-! ## The assumptions can all hold at once

World 2 of part 1: the leader's clock gains one unit in every thousand. That is a
drift of 1000 parts per million. -/

theorem world2_drift_ppm : DriftPpm fastLeader followerExample 1000 0 10000 := by
  intro s s' _ _ _
  simp only [offset, fastLeader, followerExample]
  constructor <;> omega

theorem follower_never_backwards : NeverBackwards followerExample := by
  intro a b h
  simp only [followerExample]
  omega

theorem world2_all_honest : AllHonest fastLeader followerExample 0 10000 [world2] :=
  ⟨⟨2000, 2300, 2500, 2600, world2_honest, by decide, by decide, by decide, by decide⟩,
    True.intro⟩

/-- The row for the instant 9000 in world 2, as the standard writes it. -/
example : writeRow 1000 1000 0 9000 [world2] = some ⟨9117, 209, true⟩ := by decide

/-- Theorem 17 applied in world 2. The leader's clock shows 9024 at instant 9000.
The written leader time is 9117 and the written gap is 209. -/
example :
    fastLeader 9000 - 9117 ≤ 209 ∧ 9117 - fastLeader 9000 ≤ 209 :=
  written_row_is_honest fastLeader followerExample fastLeader_never_backwards
    follower_never_backwards 1000 0 10000 (by decide) world2_drift_ppm
    9000 (by decide) (by decide) 9000 0 (by decide) (by decide)
    1000 [world2] world2_all_honest ⟨9117, 209, true⟩ (by decide)

end MutualSync

#print axioms MutualSync.dist_of_le
#print axioms MutualSync.dist_of_ge
#print axioms MutualSync.driftFor_mono
#print axioms MutualSync.drift_step
#print axioms MutualSync.upper_at_row
#print axioms MutualSync.lower_at_row
#print axioms MutualSync.tighten_sound
#print axioms MutualSync.row_interval_sound
#print axioms MutualSync.written_row_is_honest
#print axioms MutualSync.inside_row_is_within_bar
#print axioms MutualSync.never_unknown_while_honest
#print axioms MutualSync.same_instant_rows_agree
#print axioms MutualSync.difference_of_rows
#print axioms MutualSync.written_fine_row_is_honest
#print axioms MutualSync.driftFor_split
#print axioms MutualSync.product_fits
#print axioms MutualSync.dist_shift
#print axioms MutualSync.driftFor_shift
#print axioms MutualSync.upperAt_shift
#print axioms MutualSync.lowerAt_shift
#print axioms MutualSync.tighten_shift
#print axioms MutualSync.rowInterval_shift
#print axioms MutualSync.rows_keep_order
#print axioms MutualSync.world2_drift_ppm
#print axioms MutualSync.follower_never_backwards
#print axioms MutualSync.world2_all_honest
