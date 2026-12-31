/-
  mutual Sync, part 6: the limits of version 0.1, and the row as a program writes it.

  Parts 1 to 5 use whole numbers of any size and have no limits. A program
  works inside the limits of rule S15, and it marks a row "unknown" if any
  value is outside them. This file defines this behaviour as well.
  `followerRow` and `leaderRow` are the arithmetic of rules S15 to S18,
  including the limits. `anyRow` is the whole rule for a row: first the two
  rules that come before the arithmetic (rules S3 and S6), then the arithmetic.

  This file proves the following.

    Theorem 33  Inside the limits, the four numbers of a row are small, however
                many exchanges there are: both ends of the interval, the leader
                time and the gap are smaller than 2^54 in absolute value. A
                signed 64-bit number holds values up to 2^63 - 1. The one
                multiplication fits as well, by Theorem 24. (It is not stated
                here that every single step of a program fits. For the version
                in C the model checker shows this, with up to three exchanges.)
    Theorem 34  Under conditions A1 to A5, the row that a program writes
                satisfies the promise, however it was computed: with the
                midpoint, with a finer estimate, or as a row of the leader. A
                row marked "inside" is within the bar. Theorem 32 is also
                proved here for such rows.
    Theorem 35  The promise from end to end, in one statement, for a row of a
                follower. The theorem assumes two clocks with stated clock
                figures, stamps that were read on the safe side and belong
                together, and a device time that is correct to within its own
                figure. Whatever a program then writes for the row satisfies
                the promise. Nothing else is assumed: no drift rule, no limits,
                no condition on the sign of any number, no window of time. An
                example with two clocks that drift apart shows that these
                conditions can all hold at once.
    Theorem 36  The same for clocks that keep their figures during the session
                only, which is all that rule S13 requires of a clock.
    Theorem 37  Promise P4 for the row of a program: with at least one
                exchange, every value inside the limits and the conditions
                satisfied, the row is never "unknown".
    Theorem 38  The mark of every row that is written, of a follower or of
                the leader, states exactly whether the gap is within the bar
                (rule S19).
    Theorem 39  The whole rule. A row of a stream whose instant is "arrival"
                or "packet", and a row without an own figure, are never
                written (rules S3 and S6). Every other row is what the
                arithmetic writes. While the conditions hold, whatever `anyRow`
                writes therefore satisfies the promise.

  Theorem 33 rests on Theorem 28: each end of the interval is the end of a
  single exchange, so the numbers do not grow with the length of the list.

  Because the limits are part of the definitions here, Lean can also be run as
  a program on any input, inside the limits or not (MutualSyncRun.lean). The
  test diff_test.py compares that program with the versions in Python and in
  C, result by result.

      lean -o MutualSyncBound.olean MutualSyncBound.lean
      LEAN_PATH=. lean -o MutualSyncRecord.olean MutualSyncRecord.lean
      LEAN_PATH=. lean -o MutualSyncInterval.olean MutualSyncInterval.lean
      LEAN_PATH=. lean -o MutualSyncClocks.olean MutualSyncClocks.lean
      LEAN_PATH=. lean MutualSyncLimits.lean
  Lean prints one line for each `#print axioms` at the end, and nothing else.
-/
import MutualSyncInterval
import MutualSyncClocks

namespace MutualSync

/-! ## The limits of rule S15 -/

/-- A device time or a stamp inside the limits: at least 0 and below 2^52. -/
def timeOk (t : Int) : Bool := decide (0 ≤ t ∧ t < 4503599627370496)

/-- An own figure inside the limits: at least 0 and below 2^32. -/
def ownOk (f : Int) : Bool := decide (0 ≤ f ∧ f < 4294967296)

/-- An allowance inside the limits: from 0 to 1000 parts per million. -/
def allowanceOk (R : Int) : Bool := decide (0 ≤ R ∧ R ≤ 1000)

/-- A bar inside the limits: at least 0. -/
def barOk (bar : Int) : Bool := decide (0 ≤ bar)

/-- All four stamps of an exchange are inside the limits. -/
def Stamps.ok (e : Stamps) : Bool :=
  timeOk e.t1 && timeOk e.t2 && timeOk e.t3 && timeOk e.t4

/-- Every exchange of a list is inside the limits. -/
def allOk : List Stamps → Bool
  | [] => true
  | e :: es => e.ok && allOk es

/-- The limits for a row of a follower: the allowance, the own figure, the
device time, the bar, and every stamp of every exchange that counts for the
row. -/
def limitsOk (bar R f x : Int) (es : List Stamps) : Bool :=
  allowanceOk R && ownOk f && timeOk x && barOk bar && allOk es

/-! ## The row as a program writes it -/

/-- The row with the estimate of a finer method, if there is such an estimate
and it lies inside the interval (rule S18). -/
def fineRow (bar R f x : Int) (g : Option Int) (es : List Stamps) : Option Written :=
  match g with
  | some g' => writeRowFine bar R f x g' es
  | none => none

/-- The row of a follower once the limits have been checked: with the finer
estimate if that can be used, and with the midpoint otherwise. The second part
of the result states which of the two was used. -/
def rowInLimits (bar R f x : Int) (g : Option Int) (es : List Stamps) :
    Option (Written × Bool) :=
  match fineRow bar R f x g es with
  | some w => some (w, true)
  | none =>
    match writeRow bar R f x es with
    | some w => some (w, false)
    | none => none

/-- A row of a follower, as a program writes it (rules S15, S16 and S18).
`none` stands for the mark "unknown". -/
def followerRow (bar R f x : Int) (g : Option Int) (es : List Stamps) :
    Option (Written × Bool) :=
  match limitsOk bar R f x es with
  | true => rowInLimits bar R f x g es
  | false => none

/-- A row of the leader, as a program writes it (rules S15 and S17). The
leader's own clock is the timeline, and the gap is the own figure. -/
def leaderRow (bar f x : Int) : Option Written :=
  match ownOk f && timeOk x && barOk bar with
  | true => some { leader := x, gap := f, inside := decide (f ≤ bar) }
  | false => none

/-- A row of any stream, as a program writes it: first the two rules that come
before the arithmetic, then the arithmetic. `leader` states whose row it is.
`measured` is false for a stream whose instant is of the kind "arrival" or
"packet", because it is not known how long before that instant the measurement
happened (rule S3). `f` is the own figure of the row, or `none` for a row that
has none (rule S6). `none` as the result stands for the mark "unknown". For a
row of the leader the allowance, the estimate and the exchanges are not used,
and the second part of the result is `false`. -/
def anyRow (leader measured : Bool) (bar R : Int) (f : Option Int) (x : Int)
    (g : Option Int) (es : List Stamps) : Option (Written × Bool) :=
  match measured, f with
  | true, some f' =>
    match leader with
    | true =>
      match leaderRow bar f' x with
      | some w => some (w, false)
      | none => none
    | false => followerRow bar R f' x g es
  | _, _ => none

/-! ## What the limits give -/

theorem allOk_mem : ∀ (es : List Stamps), allOk es = true → ∀ e, e ∈ es → e.ok = true := by
  intro es
  induction es with
  | nil =>
    intro _ e he
    cases he
  | cons a as ih =>
    intro h e he
    simp only [allOk, Bool.and_eq_true] at h
    cases he with
    | head => exact h.1
    | tail _ hm => exact ih h.2 e hm

/-- The limits, as plain statements. -/
theorem limitsOk_spec (bar R f x : Int) (es : List Stamps)
    (h : limitsOk bar R f x es = true) :
    0 ≤ R ∧ R ≤ 1000 ∧ 0 ≤ f ∧ f < 4294967296 ∧ 0 ≤ x ∧ x < 4503599627370496 ∧
    0 ≤ bar ∧ ∀ e, e ∈ es → e.ok = true := by
  simp only [limitsOk, allowanceOk, ownOk, timeOk, barOk, Bool.and_eq_true,
    decide_eq_true_eq] at h
  obtain ⟨⟨⟨⟨⟨hR0, hR⟩, ⟨hf0, hf⟩⟩, ⟨hx0, hx⟩⟩, hbar⟩, hall⟩ := h
  exact ⟨hR0, hR, hf0, hf, hx0, hx, hbar, allOk_mem es hall⟩

theorem allOk_of_mem : ∀ (es : List Stamps), (∀ e, e ∈ es → e.ok = true) → allOk es = true := by
  intro es
  induction es with
  | nil =>
    intro _
    rfl
  | cons a as ih =>
    intro h
    simp only [allOk, Bool.and_eq_true]
    exact ⟨h a (List.Mem.head _), ih (fun e he => h e (List.Mem.tail _ he))⟩

/-- The limits, as plain statements, both ways: the check of a program passes
exactly if every value is inside the limits of rule S15. -/
theorem limitsOk_iff (bar R f x : Int) (es : List Stamps) :
    limitsOk bar R f x es = true ↔
      (0 ≤ R ∧ R ≤ 1000 ∧ 0 ≤ f ∧ f < 4294967296 ∧ 0 ≤ x ∧ x < 4503599627370496 ∧
       0 ≤ bar ∧ ∀ e, e ∈ es → e.ok = true) := by
  constructor
  · exact limitsOk_spec bar R f x es
  · intro h
    obtain ⟨hR0, hR, hf0, hf, hx0, hx, hbar, hall⟩ := h
    simp only [limitsOk, allowanceOk, ownOk, timeOk, barOk, Bool.and_eq_true,
      decide_eq_true_eq]
    exact ⟨⟨⟨⟨⟨hR0, hR⟩, ⟨hf0, hf⟩⟩, ⟨hx0, hx⟩⟩, hbar⟩, allOk_of_mem es hall⟩

/-- Two lists with the same exchanges pass the check of the limits together or
not at all. -/
theorem allOk_same (es es' : List Stamps) (hsame : ∀ e, e ∈ es ↔ e ∈ es') :
    allOk es = allOk es' := by
  cases h : allOk es with
  | true =>
    have := allOk_of_mem es' (fun e he => allOk_mem es h e ((hsame e).2 he))
    rw [this]
  | false =>
    cases h' : allOk es' with
    | false => rfl
    | true =>
      have := allOk_of_mem es (fun e he => allOk_mem es' h' e ((hsame e).1 he))
      rw [this] at h
      cases h

/-- Inside the limits, both ends of one exchange are smaller than 2^53 in
absolute value. The drift is at most 4 503 603 922 339 ns, which is 1000 parts
per million of the longest stretch, plus 2. -/
theorem ends_stay_small (R f x : Int) (e : Stamps)
    (hR0 : 0 ≤ R) (hR : R ≤ 1000) (hf0 : 0 ≤ f) (hf : f < 4294967296)
    (hx0 : 0 ≤ x) (hx : x < 4503599627370496) (he : e.ok = true) :
    -4508103231292835 ≤ e.lowerAt R f x ∧ e.lowerAt R f x < 4503599627370496 ∧
    -4503599627370496 < e.upperAt R f x ∧ e.upperAt R f x ≤ 4508103231292835 := by
  simp only [Stamps.ok, timeOk, Bool.and_eq_true, decide_eq_true_eq] at he
  obtain ⟨⟨⟨⟨h10, h11⟩, ⟨h20, h21⟩⟩, ⟨h30, h31⟩⟩, ⟨h40, h41⟩⟩ := he
  have d10 : 0 ≤ dist x e.t1 := by unfold dist; split <;> omega
  have d11 : dist x e.t1 < 4503599627370496 := by unfold dist; split <;> omega
  have d40 : 0 ≤ dist x e.t4 := by unfold dist; split <;> omega
  have d41 : dist x e.t4 < 4503599627370496 := by unfold dist; split <;> omega
  have p1 : 0 ≤ R * (dist x e.t1 + f) := Int.mul_nonneg hR0 (by omega)
  have q1 : R * (dist x e.t1 + f) ≤ 1000 * (dist x e.t1 + f) :=
    Int.mul_le_mul_of_nonneg_right hR (by omega)
  have p4 : 0 ≤ R * (dist x e.t4 + f) := Int.mul_nonneg hR0 (by omega)
  have q4 : R * (dist x e.t4 + f) ≤ 1000 * (dist x e.t4 + f) :=
    Int.mul_le_mul_of_nonneg_right hR (by omega)
  unfold Stamps.lowerAt Stamps.upperAt driftFor Stamps.lo Stamps.hi
  omega

/-- **Theorem 33, inside the limits no number is large.** First part: both ends
of the interval of a row are smaller than 2^54 in absolute value, for a list of
exchanges of any length. -/
theorem interval_stays_small (bar R f x : Int) (es : List Stamps)
    (hlim : limitsOk bar R f x es = true) (lo hi : Int)
    (hrow : rowInterval R f x es = some (lo, hi)) :
    -4508103231292835 ≤ lo ∧ lo < 4503599627370496 ∧
    -4503599627370496 < hi ∧ hi ≤ 4508103231292835 := by
  obtain ⟨hR0, hR, hf0, hf, hx0, hx, _, hall⟩ := limitsOk_spec bar R f x es hlim
  obtain ⟨_, ⟨el, hel, hlo⟩, _, ⟨eu, heu, hhi⟩⟩ :=
    interval_is_max_and_min R f x es lo hi hrow
  have bl := ends_stay_small R f x el hR0 hR hf0 hf hx0 hx (hall el hel)
  have bu := ends_stay_small R f x eu hR0 hR hf0 hf hx0 hx (hall eu heu)
  rw [hlo, hhi]
  exact ⟨bl.1, bl.2.1, bu.2.2.1, bu.2.2.2⟩

/-- **Theorem 33, second part: the numbers that are written.** A row that a
program writes for a follower has a leader time between -2^54 and 2^54 and a gap
between 0 and 2^54, for a list of exchanges of any length. -/
theorem numbers_stay_small (bar R f x : Int) (g : Option Int) (es : List Stamps)
    (r : Written × Bool) (hr : followerRow bar R f x g es = some r) :
    -18014398509481984 < r.1.leader ∧ r.1.leader < 18014398509481984 ∧
    0 ≤ r.1.gap ∧ r.1.gap < 18014398509481984 := by
  unfold followerRow at hr
  cases hlim : limitsOk bar R f x es with
  | false =>
    rw [hlim] at hr
    simp at hr
  | true =>
    rw [hlim] at hr
    simp only [] at hr
    obtain ⟨_, _, hf0, hf, hx0, hx, _, _⟩ := limitsOk_spec bar R f x es hlim
    unfold rowInLimits at hr
    cases hfine : fineRow bar R f x g es with
    | some w =>
      rw [hfine] at hr
      simp only [Option.some.injEq] at hr
      subst hr
      cases g with
      | none => simp [fineRow] at hfine
      | some g' =>
        simp only [fineRow] at hfine
        cases hrow : rowInterval R f x es with
        | none =>
          unfold writeRowFine at hfine
          rw [hrow] at hfine
          simp at hfine
        | some p =>
          obtain ⟨lo, hi⟩ := p
          have s := interval_stays_small bar R f x es hlim lo hi hrow
          have c := written_fine_row_covers_interval bar R f x g' es lo hi hrow w hfine
          show -18014398509481984 < w.leader ∧ w.leader < 18014398509481984 ∧
            0 ≤ w.gap ∧ w.gap < 18014398509481984
          omega
    | none =>
      rw [hfine] at hr
      cases hmid : writeRow bar R f x es with
      | none =>
        rw [hmid] at hr
        simp at hr
      | some w =>
        rw [hmid] at hr
        simp only [Option.some.injEq] at hr
        subst hr
        cases hrow : rowInterval R f x es with
        | none =>
          unfold writeRow at hmid
          rw [hrow] at hmid
          simp at hmid
        | some p =>
          obtain ⟨lo, hi⟩ := p
          have s := interval_stays_small bar R f x es hlim lo hi hrow
          have c := written_row_covers_interval bar R f x es lo hi hrow w hmid
          show -18014398509481984 < w.leader ∧ w.leader < 18014398509481984 ∧
            0 ≤ w.gap ∧ w.gap < 18014398509481984
          omega

/-! ## The program's row is honest -/

/-- **Theorem 34, the row that a program writes satisfies the promise.** For
every row that `followerRow` returns under conditions A1 to A5, with the midpoint
or with a finer estimate, what the leader's clock showed at the instant of the
event differs from the written leader time by at most the written gap. If the
row is marked "inside", the gap is within the bar. -/
theorem program_row_is_honest (L F : Clock) (hL : NeverBackwards L) (hF : NeverBackwards F)
    (R a b : Int) (hrate : DriftPpm L F R a b)
    (s : Int) (has : a ≤ s) (hsb : s ≤ b)
    (x f : Int) (hx1 : x - f ≤ F s) (hx2 : F s ≤ x + f)
    (bar : Int) (g : Option Int) (es : List Stamps) (hall : AllHonest L F a b es)
    (r : Written × Bool) (hr : followerRow bar R f x g es = some r) :
    L s - r.1.leader ≤ r.1.gap ∧ r.1.leader - L s ≤ r.1.gap ∧
    (r.1.inside = true → r.1.gap ≤ bar) := by
  unfold followerRow at hr
  cases hlim : limitsOk bar R f x es with
  | false =>
    rw [hlim] at hr
    simp at hr
  | true =>
    rw [hlim] at hr
    simp only [] at hr
    obtain ⟨hR0, _, _, _, _, _, _, _⟩ := limitsOk_spec bar R f x es hlim
    unfold rowInLimits at hr
    cases hfine : fineRow bar R f x g es with
    | some w =>
      rw [hfine] at hr
      simp only [Option.some.injEq] at hr
      subst hr
      cases g with
      | none => simp [fineRow] at hfine
      | some g' =>
        simp only [fineRow] at hfine
        have honest := written_fine_row_is_honest L F hL hF R a b hR0 hrate s has hsb
          x f hx1 hx2 bar g' es hall w hfine
        refine ⟨honest.1, honest.2, ?_⟩
        intro hin
        unfold writeRowFine at hfine
        cases hrow : rowInterval R f x es with
        | none =>
          rw [hrow] at hfine
          simp at hfine
        | some p =>
          obtain ⟨lo, hi⟩ := p
          rw [hrow] at hfine
          by_cases hmem : lo ≤ g' ∧ g' ≤ hi
          · simp only [hmem, and_self, ite_true, Option.some.injEq] at hfine
            subst hfine
            exact of_decide_eq_true hin
          · simp only [hmem, ite_false] at hfine
            simp at hfine
    | none =>
      rw [hfine] at hr
      cases hmid : writeRow bar R f x es with
      | none =>
        rw [hmid] at hr
        simp at hr
      | some w =>
        rw [hmid] at hr
        simp only [Option.some.injEq] at hr
        subst hr
        have honest := written_row_is_honest L F hL hF R a b hR0 hrate s has hsb
          x f hx1 hx2 bar es hall w hmid
        refine ⟨honest.1, honest.2, ?_⟩
        intro hin
        unfold writeRow at hmid
        cases hrow : rowInterval R f x es with
        | none =>
          rw [hrow] at hmid
          simp at hmid
        | some p =>
          obtain ⟨lo, hi⟩ := p
          rw [hrow] at hmid
          by_cases hle : lo ≤ hi
          · simp only [hle, ite_true, Option.some.injEq] at hmid
            subst hmid
            exact of_decide_eq_true hin
          · simp only [hle, ite_false] at hmid
            simp at hmid

/-- Theorem 34 for a row of the leader. The leader's clock is the timeline. If
the row's device time is within the own figure of what the leader's clock showed
at the instant of the event (condition A5), the written row satisfies the
promise, and a row marked "inside" has a gap within the bar. For the leader the
promise is condition A5 itself, because a program writes the device time as the
leader time and the own figure as the gap. No exchange and no clock figure is
needed. -/
theorem leader_row_is_honest (L : Clock) (s x f bar : Int)
    (hx1 : x - f ≤ L s) (hx2 : L s ≤ x + f)
    (w : Written) (hw : leaderRow bar f x = some w) :
    L s - w.leader ≤ w.gap ∧ w.leader - L s ≤ w.gap ∧ (w.inside = true → w.gap ≤ bar) := by
  unfold leaderRow at hw
  cases hlim : (ownOk f && timeOk x && barOk bar) with
  | false =>
    rw [hlim] at hw
    simp at hw
  | true =>
    rw [hlim] at hw
    simp only [Option.some.injEq] at hw
    subst hw
    refine ⟨?_, ?_, ?_⟩
    · show L s - x ≤ f
      omega
    · show x - L s ≤ f
      omega
    · intro hin
      exact of_decide_eq_true hin

/-- Inside the limits, `followerRow` without a finer estimate is `writeRow`, the
row of part 2. The theorems of parts 2 to 5 therefore apply to what a program
writes. -/
theorem followerRow_is_writeRow (bar R f x : Int) (es : List Stamps)
    (hlim : limitsOk bar R f x es = true) (w : Written) :
    followerRow bar R f x none es = some (w, false) ↔ writeRow bar R f x es = some w := by
  unfold followerRow
  rw [hlim]
  simp only []
  unfold rowInLimits
  simp only [fineRow]
  cases hmid : writeRow bar R f x es with
  | none => simp
  | some w' =>
    simp only [Option.some.injEq, Prod.mk.injEq, and_true]

/-- The same as an equation. Inside the limits and without a finer estimate, a
program writes the row of part 2, and it never states that a finer estimate was
used. -/
theorem followerRow_none_eq (bar R f x : Int) (es : List Stamps)
    (hlim : limitsOk bar R f x es = true) :
    followerRow bar R f x none es = (writeRow bar R f x es).map (fun w => (w, false)) := by
  unfold followerRow
  rw [hlim]
  simp only []
  unfold rowInLimits
  simp only [fineRow]
  cases writeRow bar R f x es <;> rfl

/-- A row that a program wrote with the midpoint is the row of part 2, even if a
finer estimate was supplied and discarded. -/
theorem middle_row_is_writeRow (bar R f x : Int) (g : Option Int) (es : List Stamps)
    (w : Written) (h : followerRow bar R f x g es = some (w, false)) :
    writeRow bar R f x es = some w := by
  unfold followerRow at h
  cases hlim : limitsOk bar R f x es with
  | false =>
    rw [hlim] at h
    simp at h
  | true =>
    rw [hlim] at h
    simp only [] at h
    unfold rowInLimits at h
    cases hfine : fineRow bar R f x g es with
    | some w' =>
      rw [hfine] at h
      simp at h
    | none =>
      rw [hfine] at h
      cases hmid : writeRow bar R f x es with
      | none =>
        rw [hmid] at h
        simp at h
      | some w' =>
        rw [hmid] at h
        simp only [Option.some.injEq, Prod.mk.injEq, and_true] at h
        rw [h]

/-- A row that a program wrote with a finer estimate is the row of rule S18
for the estimate that was supplied. -/
theorem fine_row_is_writeRowFine (bar R f x : Int) (g : Option Int) (es : List Stamps)
    (w : Written) (h : followerRow bar R f x g es = some (w, true)) :
    ∃ g', g = some g' ∧ writeRowFine bar R f x g' es = some w := by
  unfold followerRow at h
  cases hlim : limitsOk bar R f x es with
  | false =>
    rw [hlim] at h
    simp at h
  | true =>
    rw [hlim] at h
    simp only [] at h
    unfold rowInLimits at h
    cases hfine : fineRow bar R f x g es with
    | some w' =>
      rw [hfine] at h
      simp only [Option.some.injEq, Prod.mk.injEq, and_true] at h
      cases g with
      | none => simp [fineRow] at hfine
      | some g' =>
        simp only [fineRow] at hfine
        exact ⟨g', rfl, by rw [← h]; exact hfine⟩
    | none =>
      rw [hfine] at h
      cases hmid : writeRow bar R f x es with
      | none =>
        rw [hmid] at h
        simp at h
      | some w' =>
        rw [hmid] at h
        simp at h

/-- **Theorem 29 for the row of a program.** Two lists with the same exchanges
give the same row: the same leader time, gap and mark, the same choice between
the midpoint and the finer estimate, or "unknown" both times. The order of the
list therefore does not matter, and an exchange that is listed twice changes
nothing (rule S16). -/
theorem same_exchanges_same_program_row (bar R f x : Int) (g : Option Int)
    (es es' : List Stamps) (hsame : ∀ e, e ∈ es ↔ e ∈ es') :
    followerRow bar R f x g es = followerRow bar R f x g es' := by
  have hi := same_exchanges_same_interval R f x es es' hsame
  have ho := allOk_same es es' hsame
  unfold followerRow limitsOk rowInLimits fineRow writeRow
  rw [ho]
  cases g with
  | none => simp only [hi]
  | some g' =>
    unfold writeRowFine
    simp only [hi]

/-! ## A first look, for the rows of a program -/

/-- What a program writes covers the interval of the row, both with the midpoint
and with a finer estimate: the two ends do not cross, the leader time lies
between the device time plus `LO` and the device time plus `HI`, and the gap,
less the own figure, reaches both. -/
theorem program_row_covers_interval (bar R f x : Int) (g : Option Int) (es : List Stamps)
    (r : Written × Bool) (hr : followerRow bar R f x g es = some r) :
    ∃ lo hi, rowInterval R f x es = some (lo, hi) ∧ lo ≤ hi ∧
      x + lo ≤ r.1.leader ∧ r.1.leader ≤ x + hi ∧
      r.1.leader - (r.1.gap - f) ≤ x + lo ∧ x + hi ≤ r.1.leader + (r.1.gap - f) := by
  unfold followerRow at hr
  cases hlim : limitsOk bar R f x es with
  | false =>
    rw [hlim] at hr
    simp at hr
  | true =>
    rw [hlim] at hr
    simp only [] at hr
    unfold rowInLimits at hr
    cases hrow : rowInterval R f x es with
    | none =>
      cases hfine : fineRow bar R f x g es with
      | some w =>
        cases g with
        | none => simp [fineRow] at hfine
        | some g' =>
          simp only [fineRow] at hfine
          unfold writeRowFine at hfine
          rw [hrow] at hfine
          simp at hfine
      | none =>
        rw [hfine] at hr
        cases hmid : writeRow bar R f x es with
        | none =>
          rw [hmid] at hr
          simp at hr
        | some w =>
          unfold writeRow at hmid
          rw [hrow] at hmid
          simp at hmid
    | some p =>
      obtain ⟨lo, hi⟩ := p
      refine ⟨lo, hi, rfl, ?_⟩
      cases hfine : fineRow bar R f x g es with
      | some w =>
        rw [hfine] at hr
        simp only [Option.some.injEq] at hr
        subst hr
        cases g with
        | none => simp [fineRow] at hfine
        | some g' =>
          simp only [fineRow] at hfine
          have c := written_fine_row_covers_interval bar R f x g' es lo hi hrow w hfine
          show lo ≤ hi ∧ x + lo ≤ w.leader ∧ w.leader ≤ x + hi ∧
            w.leader - (w.gap - f) ≤ x + lo ∧ x + hi ≤ w.leader + (w.gap - f)
          omega
      | none =>
        rw [hfine] at hr
        cases hmid : writeRow bar R f x es with
        | none =>
          rw [hmid] at hr
          simp at hr
        | some w =>
          rw [hmid] at hr
          simp only [Option.some.injEq] at hr
          subst hr
          have c := written_row_covers_interval bar R f x es lo hi hrow w hmid
          show lo ≤ hi ∧ x + lo ≤ w.leader ∧ w.leader ≤ x + hi ∧
            w.leader - (w.gap - f) ≤ x + lo ∧ x + hi ≤ w.leader + (w.gap - f)
          omega

/-- **Theorem 32 for the rows of a program.** The first look is the row that a
program computes from some exchanges. Later the row is computed again, from a
list that contains those exchanges and more. Each time the midpoint or a finer
estimate may be used, and the bar may differ. The device time, the own figure
and the allowance are the same both times, and so are the four stamps of every
exchange of the first look. If both rows are written, the later leader time lies
within the gap of the first look, less the own figure.

The theorem states nothing if the later list lacks an exchange of the first
look, or contains it with other stamps. The later row may also be "unknown". -/
theorem program_first_look_is_not_contradicted (bar bar' R f x : Int) (g g' : Option Int)
    (es es' : List Stamps) (hsub : ∀ e, e ∈ es → e ∈ es')
    (r r' : Written × Bool)
    (hr : followerRow bar R f x g es = some r)
    (hr' : followerRow bar' R f x g' es' = some r') :
    r'.1.leader - r.1.leader ≤ r.1.gap - f ∧ r.1.leader - r'.1.leader ≤ r.1.gap - f := by
  obtain ⟨lo, hi, hrow, c⟩ := program_row_covers_interval bar R f x g es r hr
  obtain ⟨lo', hi', hrow', c'⟩ := program_row_covers_interval bar' R f x g' es' r' hr'
  have n := more_exchanges_never_widen R f x es es' hsub lo hi lo' hi' hrow hrow'
  omega

/-! ## The whole promise, in one statement -/

/-- A row that is written has an allowance inside the limits. -/
theorem written_row_has_allowance_in_limits (bar R f x : Int) (g : Option Int)
    (es : List Stamps) (r : Written × Bool) (hr : followerRow bar R f x g es = some r) :
    0 ≤ R ∧ R ≤ 1000 := by
  unfold followerRow at hr
  cases hlim : limitsOk bar R f x es with
  | false =>
    rw [hlim] at hr
    simp at hr
  | true =>
    obtain ⟨h0, h1, _⟩ := limitsOk_spec bar R f x es hlim
    exact ⟨h0, h1⟩

/-- An exchange that satisfies conditions A2 and A4 in a window (`HonestIn`)
satisfies them in any wider window. -/
theorem honestIn_widen (L F : Clock) (a b a' b' : Int) (ha : a' ≤ a) (hb : b ≤ b')
    (e : Stamps) (h : HonestIn L F a b e) : HonestIn L F a' b' e := by
  obtain ⟨s1, s2, s3, s4, hh, h1, h2, h3, h4⟩ := h
  exact ⟨s1, s2, s3, s4, hh, by omega, by omega, by omega, by omega⟩

theorem allHonest_widen (L F : Clock) (a b a' b' : Int) (ha : a' ≤ a) (hb : b ≤ b') :
    ∀ es : List Stamps, AllHonest L F a b es → AllHonest L F a' b' es := by
  intro es
  induction es with
  | nil =>
    intro _
    exact True.intro
  | cons e es ih =>
    intro h
    exact ⟨honestIn_widen L F a b a' b' ha hb e h.1, ih h.2⟩

/-- For any three whole numbers there is a whole number that is not larger than
any of them. -/
theorem below_three (p q r : Int) : ∃ m : Int, m ≤ p ∧ m ≤ q ∧ m ≤ r := by
  cases Int.le_total p q with
  | inl h1 =>
    cases Int.le_total p r with
    | inl h2 => exact ⟨p, by omega, by omega, by omega⟩
    | inr h2 => exact ⟨r, by omega, by omega, by omega⟩
  | inr h1 =>
    cases Int.le_total q r with
    | inl h2 => exact ⟨q, by omega, by omega, by omega⟩
    | inr h2 => exact ⟨r, by omega, by omega, by omega⟩

/-- For any three whole numbers there is also a whole number that is not smaller
than any of them. -/
theorem above_three (p q r : Int) : ∃ m : Int, p ≤ m ∧ q ≤ m ∧ r ≤ m := by
  cases Int.le_total p q with
  | inl h1 =>
    cases Int.le_total q r with
    | inl h2 => exact ⟨r, by omega, by omega, by omega⟩
    | inr h2 => exact ⟨q, by omega, by omega, by omega⟩
  | inr h1 =>
    cases Int.le_total p r with
    | inl h2 => exact ⟨r, by omega, by omega, by omega⟩
    | inr h2 => exact ⟨p, by omega, by omega, by omega⟩

/-- The theorems of part 2 name a window of time that contains the row and its
exchanges. A list of exchanges is finite, so such a window always exists: if the
stamps of every exchange were read at some instants as conditions A2 and A4
require, there is a window that contains all the exchanges (`AllHonest`), and
the instant of the row as well. -/
theorem window_exists (L F : Clock) (s : Int) :
    ∀ es : List Stamps, (∀ e, e ∈ es → ∃ s1 s2 s3 s4, Honest L F e s1 s2 s3 s4) →
      ∃ a b, a ≤ s ∧ s ≤ b ∧ AllHonest L F a b es := by
  intro es
  induction es with
  | nil =>
    intro _
    exact ⟨s, s, Int.le_refl s, Int.le_refl s, True.intro⟩
  | cons e es ih =>
    intro h
    obtain ⟨a, b, has, hsb, hall⟩ := ih (fun e' he' => h e' (List.Mem.tail _ he'))
    obtain ⟨s1, s2, s3, s4, hh⟩ := h e (List.Mem.head _)
    obtain ⟨a', ha1, ha2, ha3⟩ := below_three a s1 s4
    obtain ⟨b', hb1, hb2, hb3⟩ := above_three b s1 s4
    refine ⟨a', b', by omega, by omega, ?_, ?_⟩
    · exact ⟨s1, s2, s3, s4, hh, ha2, hb2, ha3, hb3⟩
    · exact allHonest_widen L F a b a' b' ha1 hb1 es hall

/-- A step towards Theorem 35: the promise with a window of time named, and
with the conditions on the two clock figures written out. Theorem 35 shows that
neither is needed. -/
theorem promise_in_a_window (l fc : Clock) (PL PF : Int)
    (hPL : 0 ≤ PL) (hPF : 0 ≤ PF) (hsum : PL + PF ≤ 998)
    (hl : IdealClock l PL) (hf : IdealClock fc PF)
    (a b s : Int) (has : a ≤ s) (hsb : s ≤ b)
    (x f : Int) (hx1 : x - f ≤ shown fc s) (hx2 : shown fc s ≤ x + f)
    (bar : Int) (g : Option Int) (es : List Stamps)
    (hall : AllHonest (shown l) (shown fc) a b es)
    (r : Written × Bool) (hr : followerRow bar (PL + PF + 2) f x g es = some r) :
    shown l s - r.1.leader ≤ r.1.gap ∧ r.1.leader - shown l s ≤ r.1.gap ∧
    (r.1.inside = true →
      shown l s - r.1.leader ≤ bar ∧ r.1.leader - shown l s ≤ bar) := by
  have h := program_row_is_honest (shown l) (shown fc)
    (shown_never_backwards l hl.1) (shown_never_backwards fc hf.1)
    (PL + PF + 2) a b (drift_from_clock_figures l fc PL PF hPL hPF hsum hl hf a b)
    s has hsb x f hx1 hx2 bar g es hall r hr
  refine ⟨h.1, h.2.1, ?_⟩
  intro hin
  have hb := h.2.2 hin
  omega

/-- **Theorem 35, the promise from end to end**, for a row of a follower. The
leader's and the follower's clocks are ideal clocks with the clock figures `PL`
and `PF`, read in whole nanoseconds, and the allowance is `PL + PF + 2` (rule
S13). The stamps of every exchange of the list were read at some instants as
conditions A2 and A4 require. The row's device time is within its own figure of
what the follower's clock showed at the instant `s` of the event (A5). Whatever
a program then writes for the row, with the midpoint or with a finer estimate,
satisfies the promise: what the leader's clock showed at the instant of the
event differs from the written leader time by at most the written gap (P1), and
by at most the bar if the row is marked "inside" (P2).

Nothing else is assumed: no drift rule, no limits, no condition on the sign of
any number, no window of time. A row that is written has passed the check of the
limits, so the allowance is at most 1000. A clock figure cannot be negative
(`figure_nonneg`). A window that contains the row and all its exchanges always
exists (`window_exists`). -/
theorem promise_end_to_end (l fc : Clock) (PL PF : Int)
    (hl : IdealClock l PL) (hf : IdealClock fc PF)
    (s : Int)
    (x f : Int) (hx1 : x - f ≤ shown fc s) (hx2 : shown fc s ≤ x + f)
    (bar : Int) (g : Option Int) (es : List Stamps)
    (hall : ∀ e, e ∈ es → ∃ s1 s2 s3 s4, Honest (shown l) (shown fc) e s1 s2 s3 s4)
    (r : Written × Bool) (hr : followerRow bar (PL + PF + 2) f x g es = some r) :
    shown l s - r.1.leader ≤ r.1.gap ∧ r.1.leader - shown l s ≤ r.1.gap ∧
    (r.1.inside = true →
      shown l s - r.1.leader ≤ bar ∧ r.1.leader - shown l s ≤ bar) := by
  have hPL := figure_nonneg l PL hl
  have hPF := figure_nonneg fc PF hf
  have hR := written_row_has_allowance_in_limits bar (PL + PF + 2) f x g es r hr
  obtain ⟨a, b, has, hsb, hall'⟩ := window_exists (shown l) (shown fc) s es hall
  exact promise_in_a_window l fc PL PF hPL hPF (by omega) hl hf a b s has hsb x f hx1 hx2
    bar g es hall' r hr

/-! ## Clocks that keep their figures during the session only -/

/-- Stamps that satisfy conditions A2 and A4 still satisfy them when each clock
is treated as standing still outside the stretch from `a` to `b`, if all four
instants of every exchange lie in that stretch. -/
theorem allHonest_held (l f : Clock) (a b : Int) :
    ∀ es : List Stamps,
      (∀ e, e ∈ es → ∃ s1 s2 s3 s4, Honest (shown l) (shown f) e s1 s2 s3 s4 ∧
          a ≤ s1 ∧ a ≤ s3 ∧ s2 ≤ b ∧ s4 ≤ b) →
      AllHonest (shown (heldOutside l a b)) (shown (heldOutside f a b)) a b es := by
  intro es
  induction es with
  | nil =>
    intro _
    exact True.intro
  | cons e es ih =>
    intro h
    obtain ⟨s1, s2, s3, s4, hh, h1, h3, h2, h4⟩ := h e (List.Mem.head _)
    have q := hh.question_sent_before_received
    have r := hh.answer_sent_before_received
    refine ⟨⟨s1, s2, s3, s4, ⟨?_, ?_, ?_, ?_, q, r⟩, h1, by omega, by omega, h4⟩,
      ih (fun e' he' => h e' (List.Mem.tail _ he'))⟩
    · rw [shown_held_inside f a b s1 h1 (by omega)]
      exact hh.read1
    · rw [shown_held_inside l a b s2 (by omega) h2]
      exact hh.read2
    · rw [shown_held_inside l a b s3 h3 (by omega)]
      exact hh.read3
    · rw [shown_held_inside f a b s4 (by omega) h4]
      exact hh.read4

/-- **Theorem 36, the promise for clocks that keep their figures during the
session only.** Rule S13 requires a clock to keep its figure over any part of a
session. It states nothing about the time before the session and after it. Here
the two clocks keep their figures `PL` and `PF`, which are not negative, from
instant `a` to instant `b`. The instant of the row and all four instants of
every exchange lie in that stretch. With the other conditions as in Theorem 35,
its conclusion holds. Nothing is assumed about either clock outside the stretch:
it may have been set to a new value just before, or have run backwards. -/
theorem promise_during_a_session (l fc : Clock) (PL PF : Int) (hPL : 0 ≤ PL) (hPF : 0 ≤ PF)
    (a b : Int) (hl : IdealClockOn l PL a b) (hf : IdealClockOn fc PF a b)
    (s : Int) (has : a ≤ s) (hsb : s ≤ b)
    (x f : Int) (hx1 : x - f ≤ shown fc s) (hx2 : shown fc s ≤ x + f)
    (bar : Int) (g : Option Int) (es : List Stamps)
    (hall : ∀ e, e ∈ es → ∃ s1 s2 s3 s4, Honest (shown l) (shown fc) e s1 s2 s3 s4 ∧
        a ≤ s1 ∧ a ≤ s3 ∧ s2 ≤ b ∧ s4 ≤ b)
    (r : Written × Bool) (hr : followerRow bar (PL + PF + 2) f x g es = some r) :
    shown l s - r.1.leader ≤ r.1.gap ∧ r.1.leader - shown l s ≤ r.1.gap ∧
    (r.1.inside = true →
      shown l s - r.1.leader ≤ bar ∧ r.1.leader - shown l s ≤ bar) := by
  have hR := written_row_has_allowance_in_limits bar (PL + PF + 2) f x g es r hr
  have hab : a ≤ b := by omega
  have el := shown_held_inside l a b s has hsb
  have ef := shown_held_inside fc a b s has hsb
  have h := program_row_is_honest (shown (heldOutside l a b)) (shown (heldOutside fc a b))
    (shown_never_backwards _ (held_never_backwards l PL a b hab hl))
    (shown_never_backwards _ (held_never_backwards fc PF a b hab hf))
    (PL + PF + 2) a b (drift_held l fc PL PF hPL hPF (by omega) a b hl hf)
    s has hsb x f (by rw [ef]; exact hx1) (by rw [ef]; exact hx2) bar g es
    (allHonest_held l fc a b es hall) r hr
  rw [el] at h
  refine ⟨h.1, h.2.1, ?_⟩
  intro hin
  have hb := h.2.2 hin
  omega

/-! ## Promise P4: never "unknown" while the conditions hold -/

/-- **Theorem 37, promise P4 for the row of a program.** With at least one
exchange, every value inside the limits of rule S15, and conditions A1 to A5
satisfied, a program writes a row, with or without a finer estimate. The mark
"unknown" for a list that is not empty, with every value inside the limits,
therefore means that a condition was violated. This is Theorem 19 for what a
program writes. -/
theorem program_row_never_unknown_while_honest (L F : Clock) (hL : NeverBackwards L)
    (hF : NeverBackwards F)
    (R a b : Int) (hrate : DriftPpm L F R a b)
    (s : Int) (has : a ≤ s) (hsb : s ≤ b)
    (x f : Int) (hx1 : x - f ≤ F s) (hx2 : F s ≤ x + f)
    (bar : Int) (g : Option Int) (e : Stamps) (es : List Stamps)
    (hall : AllHonest L F a b (e :: es))
    (hlim : limitsOk bar R f x (e :: es) = true) :
    followerRow bar R f x g (e :: es) ≠ none := by
  obtain ⟨hR0, _⟩ := limitsOk_spec bar R f x (e :: es) hlim
  have h19 := never_unknown_while_honest L F hL hF R a b hR0 hrate s has hsb x f hx1 hx2
    bar e es hall
  unfold followerRow
  rw [hlim]
  simp only []
  unfold rowInLimits
  cases fineRow bar R f x g (e :: es) with
  | some w => simp
  | none =>
    cases hw : writeRow bar R f x (e :: es) with
    | none => exact absurd hw h19
    | some w => simp

/-- Theorem 37 from end to end, with the conditions of Theorem 35: two clocks
with stated clock figures, stamps that were read on the safe side and belong
together, and a device time that is correct to within its own figure. With at
least one exchange, and every value inside the limits, the row is not
"unknown". -/
theorem never_unknown_end_to_end (l fc : Clock) (PL PF : Int)
    (hl : IdealClock l PL) (hf : IdealClock fc PF)
    (s : Int) (x f : Int) (hx1 : x - f ≤ shown fc s) (hx2 : shown fc s ≤ x + f)
    (bar : Int) (g : Option Int) (e : Stamps) (es : List Stamps)
    (hall : ∀ e', e' ∈ e :: es → ∃ s1 s2 s3 s4, Honest (shown l) (shown fc) e' s1 s2 s3 s4)
    (hlim : limitsOk bar (PL + PF + 2) f x (e :: es) = true) :
    followerRow bar (PL + PF + 2) f x g (e :: es) ≠ none := by
  have hPL := figure_nonneg l PL hl
  have hPF := figure_nonneg fc PF hf
  obtain ⟨hR0, hR1, _⟩ := limitsOk_spec bar (PL + PF + 2) f x (e :: es) hlim
  obtain ⟨a, b, has, hsb, hall'⟩ := window_exists (shown l) (shown fc) s (e :: es) hall
  exact program_row_never_unknown_while_honest (shown l) (shown fc)
    (shown_never_backwards l hl.1) (shown_never_backwards fc hf.1) (PL + PF + 2) a b
    (drift_from_clock_figures l fc PL PF hPL hPF (by omega) hl hf a b)
    s has hsb x f hx1 hx2 bar g e es hall' hlim

/-! ## The mark -/

theorem writeRow_mark (bar R f x : Int) (es : List Stamps) (w : Written)
    (hw : writeRow bar R f x es = some w) : (w.inside = true ↔ w.gap ≤ bar) := by
  unfold writeRow at hw
  cases hrow : rowInterval R f x es with
  | none =>
    rw [hrow] at hw
    simp at hw
  | some p =>
    obtain ⟨lo, hi⟩ := p
    rw [hrow] at hw
    simp only [] at hw
    by_cases hle : lo ≤ hi
    · simp only [hle, ite_true, Option.some.injEq] at hw
      subst hw
      exact ⟨of_decide_eq_true, decide_eq_true⟩
    · simp only [hle, ite_false] at hw
      simp at hw

theorem writeRowFine_mark (bar R f x g : Int) (es : List Stamps) (w : Written)
    (hw : writeRowFine bar R f x g es = some w) : (w.inside = true ↔ w.gap ≤ bar) := by
  unfold writeRowFine at hw
  cases hrow : rowInterval R f x es with
  | none =>
    rw [hrow] at hw
    simp at hw
  | some p =>
    obtain ⟨lo, hi⟩ := p
    rw [hrow] at hw
    simp only [] at hw
    by_cases hle : lo ≤ g ∧ g ≤ hi
    · simp only [hle, and_self, ite_true, Option.some.injEq] at hw
      subst hw
      exact ⟨of_decide_eq_true, decide_eq_true⟩
    · simp only [hle, ite_false] at hw
      simp at hw

/-- **Theorem 38, the mark is exact.** A row that a program writes for a
follower is marked "inside" exactly if its gap is not larger than the bar
(rule S19). Theorem 34 states one half of this: "inside" means that the gap is
within the bar. This theorem adds the other half: a row whose gap is within the
bar is never marked "outside". -/
theorem mark_is_gap_against_bar (bar R f x : Int) (g : Option Int) (es : List Stamps)
    (r : Written × Bool) (hr : followerRow bar R f x g es = some r) :
    r.1.inside = true ↔ r.1.gap ≤ bar := by
  cases r with
  | mk w used =>
    cases used with
    | false => exact writeRow_mark bar R f x es w (middle_row_is_writeRow bar R f x g es w hr)
    | true =>
      obtain ⟨g', _, hw⟩ := fine_row_is_writeRowFine bar R f x g es w hr
      exact writeRowFine_mark bar R f x g' es w hw

/-- Rule S15 gives the bar no upper limit. No gap reaches 2^54 (Theorem 33), so
with a bar of 2^54 or more every row that is written is marked "inside". A
program whose numbers hold 64 bits can therefore treat a larger bar as 2^54. -/
theorem large_bar_marks_inside (bar R f x : Int) (g : Option Int) (es : List Stamps)
    (r : Written × Bool) (hbar : 18014398509481984 ≤ bar)
    (hr : followerRow bar R f x g es = some r) : r.1.inside = true := by
  have n := numbers_stay_small bar R f x g es r hr
  exact (mark_is_gap_against_bar bar R f x g es r hr).2 (by omega)

/-- Theorem 38 for a row of the leader: it is marked "inside" exactly if its gap,
which is its own figure, is not larger than the bar. -/
theorem leader_mark_is_gap_against_bar (bar f x : Int) (w : Written)
    (hw : leaderRow bar f x = some w) : (w.inside = true ↔ w.gap ≤ bar) := by
  unfold leaderRow at hw
  cases hlim : (ownOk f && timeOk x && barOk bar) with
  | false =>
    rw [hlim] at hw
    simp at hw
  | true =>
    rw [hlim] at hw
    simp only [Option.some.injEq] at hw
    subst hw
    exact ⟨of_decide_eq_true, decide_eq_true⟩

/-! ## The whole rule -/

/-- A row of a stream whose instant is "arrival" or "packet" is "unknown",
whatever else is known about it (rule S3). -/
theorem unmeasured_instant_is_unknown (leader : Bool) (bar R : Int) (f : Option Int) (x : Int)
    (g : Option Int) (es : List Stamps) : anyRow leader false bar R f x g es = none := by
  cases f <;> rfl

/-- A row without an own figure is "unknown" (rule S6). -/
theorem no_own_figure_is_unknown (leader measured : Bool) (bar R x : Int) (g : Option Int)
    (es : List Stamps) : anyRow leader measured bar R none x g es = none := by
  cases measured <;> rfl

/-- Any other row of a follower is what the arithmetic writes. -/
theorem any_follower_row (bar R f x : Int) (g : Option Int) (es : List Stamps) :
    anyRow false true bar R (some f) x g es = followerRow bar R f x g es := rfl

/-- Any other row of the leader is the leader's row of rule S17. -/
theorem any_leader_row (bar R f x : Int) (g : Option Int) (es : List Stamps)
    (r : Written × Bool) :
    anyRow true true bar R (some f) x g es = some r ↔
      leaderRow bar f x = some r.1 ∧ r.2 = false := by
  show (match leaderRow bar f x with
        | some w => some (w, false)
        | none => none) = some r ↔ leaderRow bar f x = some r.1 ∧ r.2 = false
  cases h : leaderRow bar f x with
  | none => simp
  | some w =>
    simp only [Option.some.injEq]
    constructor
    · intro e
      rw [← e]
      exact ⟨rfl, rfl⟩
    · intro e
      obtain ⟨e1, e2⟩ := e
      cases r with
      | mk r1 r2 =>
        simp only at e1 e2
        rw [e1, e2]

/-- **Theorem 39, the whole rule.** A program writes a row exactly if the
instant of the row's stream is a measured one, the row has an own figure, and
the arithmetic writes a row for it. In every other case the row is "unknown". -/
theorem any_row_spec (leader measured : Bool) (bar R : Int) (f : Option Int) (x : Int)
    (g : Option Int) (es : List Stamps) (r : Written × Bool) :
    anyRow leader measured bar R f x g es = some r ↔
      measured = true ∧ ∃ f', f = some f' ∧
        ((leader = true ∧ leaderRow bar f' x = some r.1 ∧ r.2 = false) ∨
         (leader = false ∧ followerRow bar R f' x g es = some r)) := by
  cases measured with
  | false =>
    rw [unmeasured_instant_is_unknown]
    simp
  | true =>
    cases f with
    | none =>
      rw [no_own_figure_is_unknown]
      simp
    | some f' =>
      cases leader with
      | true =>
        rw [any_leader_row]
        simp
      | false =>
        rw [any_follower_row]
        simp

/-- Theorem 38 for the whole rule: any row that is written, of a follower or
of the leader, is marked "inside" exactly if its gap is not larger than the
bar. -/
theorem any_row_mark (leader measured : Bool) (bar R : Int) (f : Option Int) (x : Int)
    (g : Option Int) (es : List Stamps) (r : Written × Bool)
    (hr : anyRow leader measured bar R f x g es = some r) :
    r.1.inside = true ↔ r.1.gap ≤ bar := by
  obtain ⟨_, f', _, hcase⟩ := (any_row_spec leader measured bar R f x g es r).1 hr
  cases hcase with
  | inl h => exact leader_mark_is_gap_against_bar bar f' x r.1 h.2.1
  | inr h => exact mark_is_gap_against_bar bar R f' x g es r h.2

/-- Theorem 39 with Theorem 35: under the conditions of Theorem 35, whatever the
whole rule writes for a row of a follower satisfies the promise. The condition
on the device time (A5) is required for the own figure that the row has. -/
theorem any_follower_row_is_honest (l fc : Clock) (PL PF : Int)
    (hl : IdealClock l PL) (hf : IdealClock fc PF) (s x : Int)
    (measured : Bool) (f : Option Int)
    (hx : ∀ f', f = some f' → x - f' ≤ shown fc s ∧ shown fc s ≤ x + f')
    (bar : Int) (g : Option Int) (es : List Stamps)
    (hall : ∀ e, e ∈ es → ∃ s1 s2 s3 s4, Honest (shown l) (shown fc) e s1 s2 s3 s4)
    (r : Written × Bool) (hr : anyRow false measured bar (PL + PF + 2) f x g es = some r) :
    shown l s - r.1.leader ≤ r.1.gap ∧ r.1.leader - shown l s ≤ r.1.gap ∧
    (r.1.inside = true →
      shown l s - r.1.leader ≤ bar ∧ r.1.leader - shown l s ≤ bar) := by
  obtain ⟨_, f', hf', hcase⟩ := (any_row_spec false measured bar (PL + PF + 2) f x g es r).1 hr
  cases hcase with
  | inl h => exact absurd h.1 (by decide)
  | inr h =>
    obtain ⟨hx1, hx2⟩ := hx f' hf'
    exact promise_end_to_end l fc PL PF hl hf s x f' hx1 hx2 bar g es hall r h.2

/-- Whatever the whole rule writes for a row of the leader satisfies the promise
under condition A5 alone. -/
theorem any_leader_row_is_honest (L : Clock) (s x : Int) (measured : Bool) (f : Option Int)
    (hx : ∀ f', f = some f' → x - f' ≤ L s ∧ L s ≤ x + f')
    (bar R : Int) (g : Option Int) (es : List Stamps)
    (r : Written × Bool) (hr : anyRow true measured bar R f x g es = some r) :
    L s - r.1.leader ≤ r.1.gap ∧ r.1.leader - L s ≤ r.1.gap ∧
    (r.1.inside = true → r.1.gap ≤ bar) := by
  obtain ⟨_, f', hf', hcase⟩ := (any_row_spec true measured bar R f x g es r).1 hr
  cases hcase with
  | inl h =>
    obtain ⟨hx1, hx2⟩ := hx f' hf'
    exact leader_row_is_honest L s x f' bar hx1 hx2 r.1 h.2.1
  | inr h => exact absurd h.1 (by decide)

/-! ## Theorem 35 at work: the two example clocks of part 4

The conditions of Theorem 35 can all hold at once. The example uses the two
clocks of part 4: a leader that gains 20 parts per million and a follower that
loses 20 parts per million. True time is counted in millionths of a nanosecond.
The follower sends at 10 s of true time. The leader receives 0.3 ms later and
answers after 0.2 ms more. The answer travels for 0.1 ms. Every stamp is a
reading of its clock at that instant. -/

def exampleExchange : Stamps :=
  ⟨shown losingClock 10000000000000000, shown gainingClock 10000300000000000,
   shown gainingClock 10000500000000000, shown losingClock 10000600000000000⟩

/-- The four stamps, in nanoseconds. -/
example : exampleExchange.t1 = 9999800000 ∧ exampleExchange.t2 = 10000500006 ∧
    exampleExchange.t3 = 10000700010 ∧ exampleExchange.t4 = 10000399988 := by decide

/-- The stamps of this exchange were read at these four instants as conditions A2
and A4 require. -/
theorem example_exchange_is_honest :
    Honest (shown gainingClock) (shown losingClock) exampleExchange
      10000000000000000 10000300000000000 10000500000000000 10000600000000000 :=
  ⟨rfl, rfl, rfl, rfl, by decide, by decide⟩

/-- A row at 11 s of true time, with an own figure of 0. The follower's clock
shows 10 999 780 000 ns. The program writes the leader time 11 000 280 027 ns and
the gap 241 980 ns, and marks the row "inside". -/
example : followerRow 1000000 (20 + 20 + 2) 0 (shown losingClock 11000000000000000) none
    [exampleExchange] = some (⟨11000280027, 241980, true⟩, false) := by decide

/-- At that instant the leader's clock really showed 11 000 220 000 ns, which is
60 027 ns from the written leader time and therefore within the written gap. -/
example : shown gainingClock 11000000000000000 = 11000220000 := by decide

/-- Theorem 35 gives the same result without a reading of the leader's clock. -/
example :
    shown gainingClock 11000000000000000 - 11000280027 ≤ 241980 ∧
    11000280027 - shown gainingClock 11000000000000000 ≤ 241980 :=
  have h := promise_end_to_end gainingClock losingClock 20 20
    gaining_is_ideal losing_is_ideal 11000000000000000
    (shown losingClock 11000000000000000) 0 (by decide) (by decide)
    1000000 none [exampleExchange]
    (fun e he => by
      cases he with
      | head => exact ⟨_, _, _, _, example_exchange_is_honest⟩
      | tail _ h => cases h)
    (⟨11000280027, 241980, true⟩, false) (by decide)
  ⟨h.1, h.2.1⟩

/-- Thirty seconds after the exchange the two clocks have moved 1.2 ms apart.
The written leader time is then wrong by 1 099 974 ns. The written gap is
1 459 956 ns, so the row still satisfies the promise, and it is marked
"outside". -/
example : followerRow 1000000 (20 + 20 + 2) 0 (shown losingClock 40000000000000000) none
    [exampleExchange] = some (⟨39999700026, 1459956, false⟩, false) := by decide

example : shown gainingClock 40000000000000000 - 39999700026 = 1099974 := by decide

/-! ## Theorem 36 at work: a follower that was switched on just before

The example is a follower's clock that starts at the instant 0 and loses 20
parts per million from then on. Before 0 the device was off, and the model gives
its clock a large value there, so that the clock runs backwards at 0. Such a
clock is not an ideal clock, and Theorem 35 does not apply to it. It keeps its
figure from 0 on, which is all that Theorem 36 requires of it. -/

def switchedOnClock : Clock :=
  fun s => if s < 0 then 1000000000000000000 else s - s / 50000

theorem switched_on_keeps_its_figure (b : Int) : IdealClockOn switchedOnClock 20 0 b := by
  intro s s' has hss _
  have n1 : ¬ s < 0 := by omega
  have n2 : ¬ s' < 0 := by omega
  show (if s < 0 then 1000000000000000000 else s - s / 50000)
         ≤ (if s' < 0 then 1000000000000000000 else s' - s' / 50000) ∧
       1000000 * ((if s' < 0 then 1000000000000000000 else s' - s' / 50000)
           - (if s < 0 then 1000000000000000000 else s - s / 50000))
         ≤ 1000000 * (s' - s) + 20 * (s' - s) + 1000000 ∧
       1000000 * (s' - s) - 20 * (s' - s) - 1000000
         ≤ 1000000 * ((if s' < 0 then 1000000000000000000 else s' - s' / 50000)
           - (if s < 0 then 1000000000000000000 else s - s / 50000))
  simp only [n1, n2, ite_false]
  refine ⟨?_, ?_, ?_⟩ <;> omega

/-- It runs backwards at the instant 0, so it is not an ideal clock. -/
theorem switched_on_is_not_ideal (P : Int) : ¬ IdealClock switchedOnClock P := by
  intro h
  have r := h.1 (-1) 0 (by decide)
  exact absurd r (by decide)

/-- From 0 on it shows what the losing clock of part 4 shows, so the exchange
and the row of the example above are the same. Theorem 36 gives the same
promise for them. -/
example :
    shown gainingClock 11000000000000000 - 11000280027 ≤ 241980 ∧
    11000280027 - shown gainingClock 11000000000000000 ≤ 241980 :=
  have h := promise_during_a_session gainingClock switchedOnClock 20 20 (by decide) (by decide)
    0 50000000000000000
    (ideal_clock_on_any_window gainingClock 20 gaining_is_ideal 0 50000000000000000)
    (switched_on_keeps_its_figure 50000000000000000)
    11000000000000000 (by decide) (by decide)
    (shown losingClock 11000000000000000) 0 (by decide) (by decide)
    1000000 none [exampleExchange]
    (fun e he => by
      cases he with
      | head =>
        exact ⟨10000000000000000, 10000300000000000, 10000500000000000, 10000600000000000,
          ⟨by decide, by decide, by decide, by decide, by decide, by decide⟩,
          by decide, by decide, by decide, by decide⟩
      | tail _ h => cases h)
    (⟨11000280027, 241980, true⟩, false) (by decide)
  ⟨h.1, h.2.1⟩

/-! ## The whole rule on the worked example -/

/-- The row of the worked example, in a stream with a measured instant. -/
example : anyRow false true 1000000 42 (some 0) 11000600000 none [workedNs] =
    some (⟨26000700012, 242015, true⟩, false) := by decide

/-- The same row in a stream whose instant is "arrival": unknown. -/
example : anyRow false false 1000000 42 (some 0) 11000600000 none [workedNs] = none := by
  decide

/-- The same row without an own figure: unknown. -/
example : anyRow false true 1000000 42 none 11000600000 none [workedNs] = none := by decide

/-- A row of the leader, and the same row in a stream whose instant is
"packet". -/
example : anyRow true true 1000000 0 (some 80000) 26000000000 none [] =
    some (⟨26000000000, 80000, true⟩, false) := by decide
example : anyRow true false 1000000 0 (some 80000) 26000000000 none [] = none := by decide

/-! ## The worked example of the standard, as a program writes it -/

/-- The worked example of the standard. -/
example : followerRow 1000000 42 0 11000600000 none [workedNs] =
    some (⟨26000700012, 242015, true⟩, false) := by decide

/-- The same row with a device time one step outside the limits: "unknown". -/
example : followerRow 1000000 42 0 4503599627370496 none [workedNs] = none := by decide

/-- A row of the leader: the device time is the leader time. -/
example : leaderRow 1000000 80000 11000600000 = some ⟨11000600000, 80000, true⟩ := by decide

end MutualSync

#print axioms MutualSync.allOk_mem
#print axioms MutualSync.limitsOk_spec
#print axioms MutualSync.allOk_of_mem
#print axioms MutualSync.limitsOk_iff
#print axioms MutualSync.allOk_same
#print axioms MutualSync.ends_stay_small
#print axioms MutualSync.interval_stays_small
#print axioms MutualSync.numbers_stay_small
#print axioms MutualSync.program_row_is_honest
#print axioms MutualSync.leader_row_is_honest
#print axioms MutualSync.followerRow_is_writeRow
#print axioms MutualSync.followerRow_none_eq
#print axioms MutualSync.middle_row_is_writeRow
#print axioms MutualSync.fine_row_is_writeRowFine
#print axioms MutualSync.same_exchanges_same_program_row
#print axioms MutualSync.program_row_covers_interval
#print axioms MutualSync.program_first_look_is_not_contradicted
#print axioms MutualSync.written_row_has_allowance_in_limits
#print axioms MutualSync.honestIn_widen
#print axioms MutualSync.allHonest_widen
#print axioms MutualSync.below_three
#print axioms MutualSync.above_three
#print axioms MutualSync.window_exists
#print axioms MutualSync.promise_in_a_window
#print axioms MutualSync.promise_end_to_end
#print axioms MutualSync.allHonest_held
#print axioms MutualSync.promise_during_a_session
#print axioms MutualSync.program_row_never_unknown_while_honest
#print axioms MutualSync.never_unknown_end_to_end
#print axioms MutualSync.writeRow_mark
#print axioms MutualSync.writeRowFine_mark
#print axioms MutualSync.mark_is_gap_against_bar
#print axioms MutualSync.large_bar_marks_inside
#print axioms MutualSync.leader_mark_is_gap_against_bar
#print axioms MutualSync.unmeasured_instant_is_unknown
#print axioms MutualSync.no_own_figure_is_unknown
#print axioms MutualSync.any_follower_row
#print axioms MutualSync.any_leader_row
#print axioms MutualSync.any_row_spec
#print axioms MutualSync.any_row_mark
#print axioms MutualSync.any_follower_row_is_honest
#print axioms MutualSync.any_leader_row_is_honest
#print axioms MutualSync.example_exchange_is_honest
#print axioms MutualSync.switched_on_keeps_its_figure
#print axioms MutualSync.switched_on_is_not_ideal
