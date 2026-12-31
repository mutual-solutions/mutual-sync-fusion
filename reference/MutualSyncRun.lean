/-
  mutual Sync, part 7: the proved definitions, run as a program.

  This file contains no proof. It reads cases from standard input, one per
  line, passes each to `anyRow` of part 6, which is the whole rule for a row,
  and prints the result.
  The test diff_test.py passes the same cases to the versions in Python and in
  C and compares the three, line by line. The definitions that the theorems are
  about are therefore tested against the programs directly, and not only
  through the test vectors.

  A line contains whole numbers separated by spaces. It is the same line that
  mutual_sync_cli.c reads:

      role measured has_own device_ns own_ns allowance_ppm bar_ns has_fine fine_offset_ns n
      then n times: f_send l_recv l_send f_recv

  role is 0 for a follower and 1 for the leader. measured is 0 if the instant
  of the row's stream is "arrival" or "packet". has_own is 0 if the row has no
  own figure. One line is printed per case:

      mark leader_ns gap_ns fine

  mark is 0 (unknown), 1 (inside) or 2 (outside).

      LEAN_PATH=. lean --run MutualSyncRun.lean < cases.txt

  What is not proved here: the reading of the line and the printing of the
  result. An error there would appear as a difference in the test.
-/
import MutualSyncLimits

open MutualSync

/-- The state of the reading of a line. -/
structure Scan where
  done : List Int   -- the numbers read so far, the last one first
  neg : Bool        -- a minus sign precedes the number being read
  val : Nat         -- the digits of the number being read
  digits : Bool     -- at least one digit of it has been read

/-- End the number that is being read, if there is one. -/
def Scan.close (s : Scan) : Scan :=
  if s.digits then
    { done := (if s.neg then -(Int.ofNat s.val) else Int.ofNat s.val) :: s.done,
      neg := false, val := 0, digits := false }
  else { s with neg := false }

/-- Take one more character of the line. -/
def Scan.step (s : Scan) (c : Char) : Scan :=
  if c.isDigit then { s with val := s.val * 10 + (c.toNat - 48), digits := true }
  else if c == '-' then { s.close with neg := true }
  else s.close

/-- The whole numbers of a line, in order. -/
def numbers (line : String) : List Int :=
  ((line.foldl Scan.step ⟨[], false, 0, false⟩).close).done.reverse

/-- Exchanges from a list of stamps, four stamps each. -/
def stamps : List Int → List Stamps
  | t1 :: t2 :: t3 :: t4 :: rest => ⟨t1, t2, t3, t4⟩ :: stamps rest
  | _ => []

/-- The line that is printed for one case. -/
def answer (line : String) : String :=
  match numbers line with
  | role :: measured :: hasOwn :: x :: f :: R :: bar :: hasFine :: fine :: n :: rest =>
    if rest.length ≠ 4 * n.toNat then "bad line"
    else
      match anyRow (role == 1) (measured != 0) bar R (if hasOwn == 0 then none else some f) x
          (if hasFine == 0 then none else some fine) (stamps rest) with
      | some (w, used) =>
        s!"{if w.inside then 1 else 2} {w.leader} {w.gap} {if used then 1 else 0}"
      | none => "0 0 0 0"
  | _ => "bad line"

/-- Read lines until the input ends. -/
partial def loop (inp out : IO.FS.Stream) : IO Unit := do
  let line ← inp.getLine
  if line.isEmpty then
    out.flush
  else
    out.putStr (answer line ++ "\n")
    loop inp out

def main : IO Unit := do
  loop (← IO.getStdin) (← IO.getStdout)
