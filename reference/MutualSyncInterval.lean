/-
  mutual Sync, part 5: what the interval of a row is, stated without the loop.

  Part 2 computes the interval (LO, HI) of a row by going through the list of
  exchanges once and keeping the tightest ends seen so far (`tighten`). The
  standard states it in other words (rule S16): HI is the smallest upper end
  and LO is the largest lower end. This file proves that the two agree, and
  draws four consequences.

    Theorem 28  LO is the largest lower end of the list, and HI the smallest
                upper end. Each is the end of one exchange of the list.
    Theorem 29  More exchanges never widen the interval. The order of the list
                therefore does not matter, and an exchange that is listed
                twice changes nothing.
    Theorem 30  What is written covers the interval: the leader time lies
                between the device time plus LO and the device time plus HI,
                and the gap, less the own figure, reaches both. The same holds
                for a row with a finer estimate.
    Theorem 31  No smaller gap covers the interval. For any leader time, an
                amount that reaches from it to both ends is at least the gap
                written with the midpoint, less the own figure. The midpoint
                is therefore the best choice, and a finer estimate never gives
                a smaller gap than the midpoint.
    Theorem 32  A later row does not contradict a first look. A row is computed
                from some exchanges, and again from those exchanges and more,
                with the same device time, own figure and allowance. If both
                rows are written, the later leader time lies within the earlier
                gap, less the own figure, and the later gap is not larger.

  None of the five needs an assumption about clocks or stamps. They are facts
  about the arithmetic alone, like Theorem 25.

  Theorem 32 does not state that the later row is always written. More
  exchanges can reveal a contradiction. The later row is then marked
  "unknown", and by Theorem 19 this means that a condition was violated.

      lean -o MutualSyncBound.olean MutualSyncBound.lean
      LEAN_PATH=. lean -o MutualSyncRecord.olean MutualSyncRecord.lean
      LEAN_PATH=. lean MutualSyncInterval.lean
  Lean prints one line for each `#print axioms` at the end, and nothing else.
-/
import MutualSyncRecord

namespace MutualSync

/-! ## One step of the loop -/

/-- One step of `tighten`, written out. -/
theorem tighten_cons (R f x lo hi : Int) (a : Stamps) (as : List Stamps) :
    tighten R f x lo hi (a :: as) =
      tighten R f x (if lo ≤ a.lowerAt R f x then a.lowerAt R f x else lo)
        (if a.upperAt R f x ≤ hi then a.upperAt R f x else hi) as := rfl

/-- The lower end that the loop returns. It is at least the value with which the
loop started and at least every lower end of the list, and it is one of these
values. -/
theorem tighten_lower (R f x : Int) :
    ∀ (es : List Stamps) (lo hi : Int),
      lo ≤ (tighten R f x lo hi es).1 ∧
      (∀ e, e ∈ es → e.lowerAt R f x ≤ (tighten R f x lo hi es).1) ∧
      ((tighten R f x lo hi es).1 = lo ∨
        ∃ e, e ∈ es ∧ (tighten R f x lo hi es).1 = e.lowerAt R f x) := by
  intro es
  induction es with
  | nil =>
    intro lo hi
    exact ⟨Int.le_refl lo, (fun e he => by cases he), Or.inl rfl⟩
  | cons a as ih =>
    intro lo hi
    rw [tighten_cons]
    obtain ⟨h1, h2, h3⟩ := ih (if lo ≤ a.lowerAt R f x then a.lowerAt R f x else lo)
      (if a.upperAt R f x ≤ hi then a.upperAt R f x else hi)
    have hs1 : lo ≤ (if lo ≤ a.lowerAt R f x then a.lowerAt R f x else lo) := by
      split <;> omega
    have hs2 : a.lowerAt R f x ≤ (if lo ≤ a.lowerAt R f x then a.lowerAt R f x else lo) := by
      split <;> omega
    refine ⟨Int.le_trans hs1 h1, ?_, ?_⟩
    · intro e he
      cases he with
      | head => exact Int.le_trans hs2 h1
      | tail _ hmem => exact h2 e hmem
    · cases h3 with
      | inl heq =>
        rw [heq]
        by_cases hc : lo ≤ a.lowerAt R f x
        · exact Or.inr ⟨a, List.Mem.head _, by simp only [hc, ite_true]⟩
        · exact Or.inl (by simp only [hc, ite_false])
      | inr hex =>
        obtain ⟨e, hmem, heq⟩ := hex
        exact Or.inr ⟨e, List.Mem.tail _ hmem, heq⟩

/-- The upper end that the loop returns. It is at most the value with which the
loop started and at most every upper end of the list, and it is one of these
values. -/
theorem tighten_upper (R f x : Int) :
    ∀ (es : List Stamps) (lo hi : Int),
      (tighten R f x lo hi es).2 ≤ hi ∧
      (∀ e, e ∈ es → (tighten R f x lo hi es).2 ≤ e.upperAt R f x) ∧
      ((tighten R f x lo hi es).2 = hi ∨
        ∃ e, e ∈ es ∧ (tighten R f x lo hi es).2 = e.upperAt R f x) := by
  intro es
  induction es with
  | nil =>
    intro lo hi
    exact ⟨Int.le_refl hi, (fun e he => by cases he), Or.inl rfl⟩
  | cons a as ih =>
    intro lo hi
    rw [tighten_cons]
    obtain ⟨h1, h2, h3⟩ := ih (if lo ≤ a.lowerAt R f x then a.lowerAt R f x else lo)
      (if a.upperAt R f x ≤ hi then a.upperAt R f x else hi)
    have hs1 : (if a.upperAt R f x ≤ hi then a.upperAt R f x else hi) ≤ hi := by
      split <;> omega
    have hs2 : (if a.upperAt R f x ≤ hi then a.upperAt R f x else hi) ≤ a.upperAt R f x := by
      split <;> omega
    refine ⟨Int.le_trans h1 hs1, ?_, ?_⟩
    · intro e he
      cases he with
      | head => exact Int.le_trans h1 hs2
      | tail _ hmem => exact h2 e hmem
    · cases h3 with
      | inl heq =>
        rw [heq]
        by_cases hc : a.upperAt R f x ≤ hi
        · exact Or.inr ⟨a, List.Mem.head _, by simp only [hc, ite_true]⟩
        · exact Or.inl (by simp only [hc, ite_false])
      | inr hex =>
        obtain ⟨e, hmem, heq⟩ := hex
        exact Or.inr ⟨e, List.Mem.tail _ hmem, heq⟩

/-! ## The interval by its members -/

/-- **Theorem 28, the interval is the largest lower end and the smallest upper
end.** No lower end of the list is above `LO`, and `LO` is the lower end of one
exchange of the list. No upper end is below `HI`, and `HI` is the upper end of
one exchange of the list. This is how rule S16 of the standard states it. -/
theorem interval_is_max_and_min (R f x : Int) (es : List Stamps) (lo hi : Int)
    (hrow : rowInterval R f x es = some (lo, hi)) :
    (∀ e, e ∈ es → e.lowerAt R f x ≤ lo) ∧ (∃ e, e ∈ es ∧ lo = e.lowerAt R f x) ∧
    (∀ e, e ∈ es → hi ≤ e.upperAt R f x) ∧ (∃ e, e ∈ es ∧ hi = e.upperAt R f x) := by
  cases es with
  | nil => simp [rowInterval] at hrow
  | cons a as =>
    simp only [rowInterval, Option.some.injEq] at hrow
    have hl : (tighten R f x (a.lowerAt R f x) (a.upperAt R f x) as).1 = lo := by rw [hrow]
    have hu : (tighten R f x (a.lowerAt R f x) (a.upperAt R f x) as).2 = hi := by rw [hrow]
    obtain ⟨l1, l2, l3⟩ := tighten_lower R f x as (a.lowerAt R f x) (a.upperAt R f x)
    obtain ⟨u1, u2, u3⟩ := tighten_upper R f x as (a.lowerAt R f x) (a.upperAt R f x)
    rw [hl] at l1 l2 l3
    rw [hu] at u1 u2 u3
    refine ⟨?_, ?_, ?_, ?_⟩
    · intro e he
      cases he with
      | head => exact l1
      | tail _ hmem => exact l2 e hmem
    · cases l3 with
      | inl heq => exact ⟨a, List.Mem.head _, heq⟩
      | inr hex =>
        obtain ⟨e, hmem, heq⟩ := hex
        exact ⟨e, List.Mem.tail _ hmem, heq⟩
    · intro e he
      cases he with
      | head => exact u1
      | tail _ hmem => exact u2 e hmem
    · cases u3 with
      | inl heq => exact ⟨a, List.Mem.head _, heq⟩
      | inr hex =>
        obtain ⟨e, hmem, heq⟩ := hex
        exact ⟨e, List.Mem.tail _ hmem, heq⟩

/-- **Theorem 29, more exchanges never widen the interval.** If every exchange
of one list is also in a second list, the interval of the second list lies
inside the interval of the first. -/
theorem more_exchanges_never_widen (R f x : Int) (es es' : List Stamps)
    (hsub : ∀ e, e ∈ es → e ∈ es')
    (lo hi lo' hi' : Int)
    (hrow : rowInterval R f x es = some (lo, hi))
    (hrow' : rowInterval R f x es' = some (lo', hi')) :
    lo ≤ lo' ∧ hi' ≤ hi := by
  obtain ⟨_, ⟨el, hel, hlo⟩, _, ⟨eu, heu, hhi⟩⟩ := interval_is_max_and_min R f x es lo hi hrow
  obtain ⟨hall_lo, _, hall_hi, _⟩ := interval_is_max_and_min R f x es' lo' hi' hrow'
  constructor
  · rw [hlo]
    exact hall_lo el (hsub el hel)
  · rw [hhi]
    exact hall_hi eu (hsub eu heu)

/-- Theorem 29, both ways: two lists with the same exchanges give the same
interval. The order of the list therefore does not matter, and an exchange that
is listed twice changes nothing. -/
theorem same_exchanges_same_interval (R f x : Int) (es es' : List Stamps)
    (hsame : ∀ e, e ∈ es ↔ e ∈ es') :
    rowInterval R f x es = rowInterval R f x es' := by
  cases hrow : rowInterval R f x es with
  | none =>
    cases es with
    | nil =>
      cases es' with
      | nil => rfl
      | cons a as => exact absurd ((hsame a).2 (List.Mem.head _)) (by intro h; cases h)
    | cons a as => simp [rowInterval] at hrow
  | some p =>
    obtain ⟨lo, hi⟩ := p
    cases hrow' : rowInterval R f x es' with
    | none =>
      cases es' with
      | nil =>
        cases es with
        | nil => simp [rowInterval] at hrow
        | cons a as => exact absurd ((hsame a).1 (List.Mem.head _)) (by intro h; cases h)
      | cons a as => simp [rowInterval] at hrow'
    | some p' =>
      obtain ⟨lo', hi'⟩ := p'
      have h1 := more_exchanges_never_widen R f x es es' (fun e h => (hsame e).1 h)
        lo hi lo' hi' hrow hrow'
      have h2 := more_exchanges_never_widen R f x es' es (fun e h => (hsame e).2 h)
        lo' hi' lo hi hrow' hrow
      have hlo : lo = lo' := by omega
      have hhi : hi = hi' := by omega
      rw [hlo, hhi]

/-! ## What is written, against the interval -/

/-- **Theorem 30, what is written covers the interval.** For a row that is
written with the midpoint, the two ends do not cross, and the leader time lies
between the device time plus `LO` and the device time plus `HI`. The gap, less
the own figure, reaches from the leader time to both. Twice that amount is at
most the width plus one, so the gap is no larger than the interval requires,
apart from rounding up. -/
theorem written_row_covers_interval (bar R f x : Int) (es : List Stamps) (lo hi : Int)
    (hrow : rowInterval R f x es = some (lo, hi))
    (w : Written) (hw : writeRow bar R f x es = some w) :
    lo ≤ hi ∧
    x + lo ≤ w.leader ∧ w.leader ≤ x + hi ∧
    w.leader - (w.gap - f) ≤ x + lo ∧ x + hi ≤ w.leader + (w.gap - f) ∧
    2 * (w.gap - f) ≤ hi - lo + 1 := by
  unfold writeRow at hw
  rw [hrow] at hw
  by_cases hle : lo ≤ hi
  · simp only [hle, ite_true, Option.some.injEq] at hw
    subst hw
    refine ⟨hle, ?_⟩
    show x + lo ≤ x + (lo + hi) / 2 ∧ x + (lo + hi) / 2 ≤ x + hi ∧
      x + (lo + hi) / 2 - ((hi - lo + 1) / 2 + f - f) ≤ x + lo ∧
      x + hi ≤ x + (lo + hi) / 2 + ((hi - lo + 1) / 2 + f - f) ∧
      2 * ((hi - lo + 1) / 2 + f - f) ≤ hi - lo + 1
    omega
  · simp only [hle, ite_false] at hw
    simp at hw

/-- Theorem 30 for a row with a finer estimate. The leader time lies between
the device time plus `LO` and the device time plus `HI`. The gap, less the own
figure, reaches from the leader time to both, and it is at most the whole width
of the interval. -/
theorem written_fine_row_covers_interval (bar R f x g : Int) (es : List Stamps)
    (lo hi : Int) (hrow : rowInterval R f x es = some (lo, hi))
    (w : Written) (hw : writeRowFine bar R f x g es = some w) :
    x + lo ≤ w.leader ∧ w.leader ≤ x + hi ∧
    w.leader - (w.gap - f) ≤ x + lo ∧ x + hi ≤ w.leader + (w.gap - f) ∧
    w.gap - f ≤ hi - lo := by
  unfold writeRowFine at hw
  rw [hrow] at hw
  by_cases hin : lo ≤ g ∧ g ≤ hi
  · simp only [hin, and_self, ite_true, Option.some.injEq] at hw
    subst hw
    show x + lo ≤ x + g ∧ x + g ≤ x + hi ∧
      x + g - ((if hi - g ≤ g - lo then g - lo else hi - g) + f - f) ≤ x + lo ∧
      x + hi ≤ x + g + ((if hi - g ≤ g - lo then g - lo else hi - g) + f - f) ∧
      (if hi - g ≤ g - lo then g - lo else hi - g) + f - f ≤ hi - lo
    split <;> omega
  · simp only [hin, ite_false] at hw
    simp at hw

/-- **Theorem 31, no smaller gap covers the interval.** Let `p` be any leader
time and `r` any amount such that `p - r` is at most the device time plus `LO`
and `p + r` is at least the device time plus `HI`. Then `r` is at least the gap
written with the midpoint, less the own figure. No other leader time therefore
allows a smaller gap than the midpoint. -/
theorem no_smaller_gap_covers (bar R f x : Int) (es : List Stamps) (lo hi : Int)
    (hrow : rowInterval R f x es = some (lo, hi))
    (w : Written) (hw : writeRow bar R f x es = some w)
    (p r : Int) (h1 : p - r ≤ x + lo) (h2 : x + hi ≤ p + r) :
    w.gap - f ≤ r := by
  unfold writeRow at hw
  rw [hrow] at hw
  by_cases hle : lo ≤ hi
  · simp only [hle, ite_true, Option.some.injEq] at hw
    subst hw
    show (hi - lo + 1) / 2 + f - f ≤ r
    omega
  · simp only [hle, ite_false] at hw
    simp at hw

/-- Theorem 31 applied to a finer estimate: its gap is never smaller than the
gap of the midpoint. A finer method moves the leader time, but it cannot
promise more than the exchanges allow. -/
theorem fine_gap_is_not_smaller (bar R f x g : Int) (es : List Stamps)
    (w w' : Written) (hw : writeRow bar R f x es = some w)
    (hw' : writeRowFine bar R f x g es = some w') :
    w.gap ≤ w'.gap := by
  cases hrow : rowInterval R f x es with
  | none =>
    unfold writeRow at hw
    rw [hrow] at hw
    simp at hw
  | some p =>
    obtain ⟨lo, hi⟩ := p
    have c := written_fine_row_covers_interval bar R f x g es lo hi hrow w' hw'
    have n := no_smaller_gap_covers bar R f x es lo hi hrow w hw w'.leader (w'.gap - f)
      c.2.2.1 c.2.2.2.1
    omega

/-- **Theorem 32, a later row does not contradict a first look.** A row is
computed from some exchanges, and again from a list that contains those
exchanges and more, with the same device time, own figure and allowance. If both
rows are written, the later leader time differs from the earlier one by at most
the earlier gap, less the own figure, and the later gap is not larger than the
earlier one. -/
theorem first_look_is_not_contradicted (bar R f x : Int) (es es' : List Stamps)
    (hsub : ∀ e, e ∈ es → e ∈ es')
    (w w' : Written)
    (hw : writeRow bar R f x es = some w) (hw' : writeRow bar R f x es' = some w') :
    w'.leader - w.leader ≤ w.gap - f ∧ w.leader - w'.leader ≤ w.gap - f ∧
    w'.gap ≤ w.gap := by
  cases hrow : rowInterval R f x es with
  | none =>
    unfold writeRow at hw
    rw [hrow] at hw
    simp at hw
  | some p =>
    cases hrow' : rowInterval R f x es' with
    | none =>
      unfold writeRow at hw'
      rw [hrow'] at hw'
      simp at hw'
    | some p' =>
      obtain ⟨lo, hi⟩ := p
      obtain ⟨lo', hi'⟩ := p'
      have n := more_exchanges_never_widen R f x es es' hsub lo hi lo' hi' hrow hrow'
      have c := written_row_covers_interval bar R f x es lo hi hrow w hw
      have c' := written_row_covers_interval bar R f x es' lo' hi' hrow' w' hw'
      omega

/-! ## The worked example of the standard, once more

The worked example has one exchange. A second exchange two seconds later (it is
vector 3 of the list) narrows the interval. Both orders of the list give the same
row. -/

/-- The second exchange of vector 3. -/
def secondNs : Stamps := ⟨12000000000, 27000250060, 27000350060, 12000450000⟩

/-- One exchange: the row of vector 2. -/
example : writeRow 1000000 42 80000 11000600000 [workedNs] =
    some ⟨26000700012, 322018, true⟩ := by decide

/-- Two exchanges: the row of vector 3. The gap is smaller, and the leader time
has moved by 24 962 ns, which is within the first gap. -/
example : writeRow 1000000 42 80000 11000600000 [workedNs, secondNs] =
    some ⟨26000675050, 296990, true⟩ := by decide

/-- Theorem 32 applied to the two rows above. -/
example :
    (26000675050 : Int) - 26000700012 ≤ 322018 - 80000 ∧
    (26000700012 : Int) - 26000675050 ≤ 322018 - 80000 ∧ (296990 : Int) ≤ 322018 :=
  first_look_is_not_contradicted 1000000 42 80000 11000600000 [workedNs] [workedNs, secondNs]
    (fun e he => by cases he with
      | head => exact List.Mem.head _
      | tail _ h => cases h)
    ⟨26000700012, 322018, true⟩ ⟨26000675050, 296990, true⟩ (by decide) (by decide)

/-- Theorem 29 applied: the other order of the list gives the same interval. -/
example : rowInterval 42 80000 11000600000 [workedNs, secondNs] =
    rowInterval 42 80000 11000600000 [secondNs, workedNs] :=
  same_exchanges_same_interval 42 80000 11000600000 _ _ (fun e => by
    constructor
    · intro he
      cases he with
      | head => exact List.Mem.tail _ (List.Mem.head _)
      | tail _ h =>
        cases h with
        | head => exact List.Mem.head _
        | tail _ h' => cases h'
    · intro he
      cases he with
      | head => exact List.Mem.tail _ (List.Mem.head _)
      | tail _ h =>
        cases h with
        | head => exact List.Mem.head _
        | tail _ h' => cases h')

end MutualSync

#print axioms MutualSync.tighten_cons
#print axioms MutualSync.tighten_lower
#print axioms MutualSync.tighten_upper
#print axioms MutualSync.interval_is_max_and_min
#print axioms MutualSync.more_exchanges_never_widen
#print axioms MutualSync.same_exchanges_same_interval
#print axioms MutualSync.written_row_covers_interval
#print axioms MutualSync.written_fine_row_covers_interval
#print axioms MutualSync.no_smaller_gap_covers
#print axioms MutualSync.fine_gap_is_not_smaller
#print axioms MutualSync.first_look_is_not_contradicted
