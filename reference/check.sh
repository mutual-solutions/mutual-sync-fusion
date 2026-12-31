#!/bin/sh
# Runs every check of the reference package for which it finds the tools.
#
#   sh check.sh         quick: about one minute
#   sh check.sh full    also the long simulation, 200 000 comparison cases,
#                       20 000 cases for each deliberate fault, and three
#                       exchanges in the model checker
#
# Tools: python3 (3.9 or later, no packages). Optional: lean (Lean 4, tested
# with 4.15.0 and 4.37.1), a C compiler (cc), cbmc. A missing tool gives SKIP,
# not FAIL. Set LEAN=/path/to/lean to choose a Lean binary.
#
# Nothing is written into this folder. Work files go to a temporary folder.

set -u
mode="${1:-quick}"
here=$(cd "$(dirname "$0")" && pwd)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
fail=0
skipped=0

pass() { printf 'PASS  %s\n' "$1"; }
bad()  { printf 'FAIL  %s\n' "$1"; fail=1; }
skip() { printf 'SKIP  %s\n' "$1"; skipped=1; }

cd "$here" || exit 2

# 1. The test vectors with the Python reference.
if python3 -I -B mutual_sync.py vectors.json > "$work/vectors.out" 2>&1 \
   && grep -q '^56 of 56 vectors pass$' "$work/vectors.out"; then
    pass "Python reference: $(cat "$work/vectors.out")"
else
    bad "Python reference on vectors.json"; cat "$work/vectors.out"
fi

# 2. The vector files are what the generator writes.
mkdir "$work/gen"
cp mutual_sync.py make_vectors.py "$work/gen/"
if python3 -I -B "$work/gen/make_vectors.py" > "$work/gen.out" 2>&1 \
   && cmp -s "$work/gen/vectors.json" vectors.json \
   && cmp -s "$work/gen/MutualSyncVectors.lean" MutualSyncVectors.lean; then
    pass "vectors.json and MutualSyncVectors.lean match their generator"
else
    bad "vectors.json or MutualSyncVectors.lean differ from what make_vectors.py writes"
fi

# 3. The proofs.
lean_ok=0
lean_bin="${LEAN:-}"
if [ -z "$lean_bin" ]; then
    if command -v lean > /dev/null 2>&1; then lean_bin=lean
    elif [ -x "$HOME/.elan/bin/lean" ]; then lean_bin="$HOME/.elan/bin/lean"
    fi
fi
if [ -z "$lean_bin" ]; then
    skip "Lean proofs (no lean found)"
else
    mkdir "$work/lean"
    lean_ok=1
    "$lean_bin" -o "$work/lean/MutualSyncBound.olean" MutualSyncBound.lean > "$work/bound.out" 2>&1 || lean_ok=0
    LEAN_PATH="$work/lean" "$lean_bin" -o "$work/lean/MutualSyncRecord.olean" MutualSyncRecord.lean > "$work/record.out" 2>&1 || lean_ok=0
    LEAN_PATH="$work/lean" "$lean_bin" -o "$work/lean/MutualSyncInterval.olean" MutualSyncInterval.lean > "$work/interval.out" 2>&1 || lean_ok=0
    LEAN_PATH="$work/lean" "$lean_bin" -o "$work/lean/MutualSyncClocks.olean" MutualSyncClocks.lean > "$work/clocks.out" 2>&1 || lean_ok=0
    LEAN_PATH="$work/lean" "$lean_bin" -o "$work/lean/MutualSyncLimits.olean" MutualSyncLimits.lean > "$work/limits.out" 2>&1 || lean_ok=0
    LEAN_PATH="$work/lean" "$lean_bin" MutualSyncVectors.lean > "$work/lvec.out" 2>&1 || lean_ok=0
    LEAN_PATH="$work/lean" "$lean_bin" MutualSyncRun.lean > "$work/run.out" 2>&1 || lean_ok=0
    # Every output line must be an axiom report, and none may name sorryAx.
    # There is one report for every theorem of the five files with proofs.
    cat "$work/bound.out" "$work/record.out" "$work/interval.out" "$work/limits.out" \
        "$work/lvec.out" "$work/clocks.out" "$work/run.out" > "$work/lean.out"
    other=$(grep -v 'axioms' "$work/lean.out" | grep -c . )
    sorry=$(grep -c 'sorry' "$work/lean.out")
    reports=$(grep -c 'axioms' "$work/lean.out")
    theorems=$(cat MutualSyncBound.lean MutualSyncRecord.lean MutualSyncInterval.lean \
                   MutualSyncLimits.lean MutualSyncClocks.lean | grep -c '^theorem ')
    if [ "$lean_ok" = 1 ] && [ "$other" = 0 ] && [ "$sorry" = 0 ] && [ "$reports" = 121 ] \
       && [ "$theorems" = 121 ]; then
        ver=$("$lean_bin" --version 2>/dev/null | sed -n 's/^Lean (version \([0-9.]*\).*/\1/p')
        pass "Lean $ver: seven files accepted, $reports axiom reports for $theorems theorems, no warning, no sorry"
    else
        lean_ok=0
        bad "Lean: exit ok=$lean_ok, other lines=$other, sorry=$sorry, axiom reports=$reports and theorems=$theorems (121 expected)"
        grep -v 'axioms' "$work/lean.out" | head -20
    fi
fi

# 3b. The list of theorems in README.md names every theorem, with its line.
if python3 -I -B theorems.py check > "$work/theorems.out" 2>&1; then
    pass "$(cat "$work/theorems.out")"
else
    bad "the list of theorems in README.md"; cat "$work/theorems.out"
fi

# 4. The C version against the Python reference. If step 3 passed, the Lean
#    definitions are run as a program on the same cases as well.
if command -v cc > /dev/null 2>&1; then
    if cc -std=c99 -O2 -Wall -Wextra -Wconversion -pedantic -Werror \
          -o "$work/mutual_sync_cli" mutual_sync_cli.c mutual_sync.c > "$work/cc.out" 2>&1; then
        cases=20000; [ "$mode" = full ] && cases=200000
        set -- "$work/mutual_sync_cli" "$cases"
        [ "$lean_ok" = 1 ] && set -- "$@" --lean "$lean_bin" "$work/lean"
        if python3 -I -B diff_test.py "$@" > "$work/diff.out" 2>&1; then
            pass "C against Python: $(head -1 "$work/diff.out")"
            pass "  $(sed -n 3p "$work/diff.out" | sed 's/^ *//')"
            pass "  $(sed -n 4p "$work/diff.out" | sed 's/^ *//')"
            if [ "$lean_ok" = 1 ]; then
                pass "$(grep '^Lean, run as a program' "$work/diff.out")"
            else
                skip "Lean, run as a program, against Python and C (step 3 did not pass or was skipped)"
            fi
        else
            bad "C against Python, and Lean against both"; cat "$work/diff.out"
        fi
    else
        bad "C version does not build without warnings"; cat "$work/cc.out"
    fi
else
    skip "C against Python, and Lean against both (no cc found)"
fi

# 4b. Whether the tests detect a fault. One deliberate fault at a time is
#     introduced into a copy of the C version. Each must give a result that differs.
if command -v cc > /dev/null 2>&1; then
    cases=2000; [ "$mode" = full ] && cases=20000
    if python3 -I -B mutation_test.py "$cases" > "$work/mut.out" 2>&1 \
       && grep -q '^RESULT: all [0-9]* faults are detected' "$work/mut.out"; then
        pass "deliberate faults in the C version: $(grep '^RESULT' "$work/mut.out" | sed 's/^RESULT: //')"
    else
        bad "deliberate faults in the C version"; cat "$work/mut.out"
    fi
else
    skip "deliberate faults in the C version (no cc found)"
fi

# 5. The simulation.
worlds=40; [ "$mode" = full ] && worlds=3000
if python3 -I -B simulate.py "$worlds" > "$work/sim.out" 2>&1 \
   && grep -q '^RESULT: as expected$' "$work/sim.out"; then
    pass "simulation, $worlds simulated sessions:$(sed -n 3p "$work/sim.out")"
else
    bad "simulation"; cat "$work/sim.out"
fi

# 5b. The signs of a fault (S21): one condition violated at a time.
if python3 -I -B broken.py 40 > "$work/broken.out" 2>&1 \
   && grep -q '^RESULT: as expected$' "$work/broken.out"; then
    pass "signs of a fault: 40 simulated sessions for each of $(grep -c ' every  *[0-9]* s ' "$work/broken.out") cases, two of them without a fault. No false alarm, and every large fault detected"
else
    bad "signs of a fault"; cat "$work/broken.out"
fi

# 6. The model checker on the C version.
if command -v cbmc > /dev/null 2>&1; then
    flags="--signed-overflow-check --div-by-zero-check --bounds-check --pointer-check --unwinding-assertions"
    # shellcheck disable=SC2086
    if cbmc cbmc_harness.c mutual_sync.c -DMUTUAL_SYNC_HARNESS_N=2 $flags --unwind 4 > "$work/cbmc2.out" 2>&1 \
       && grep -q '^VERIFICATION SUCCESSFUL$' "$work/cbmc2.out"; then
        pass "CBMC, any inputs, up to 2 exchanges: $(grep 'failed' "$work/cbmc2.out" | tail -1)"
    else
        bad "CBMC with 2 exchanges"; tail -20 "$work/cbmc2.out"
    fi
    if [ "$mode" = full ]; then
        # shellcheck disable=SC2086
        if cbmc cbmc_harness.c mutual_sync.c -DMUTUAL_SYNC_HARNESS_N=3 $flags --unwind 5 > "$work/cbmc3.out" 2>&1 \
           && grep -q '^VERIFICATION SUCCESSFUL$' "$work/cbmc3.out"; then
            pass "CBMC, any inputs, up to 3 exchanges: $(grep 'failed' "$work/cbmc3.out" | tail -1)"
        else
            bad "CBMC with 3 exchanges"; tail -20 "$work/cbmc3.out"
        fi
    fi
else
    skip "CBMC (no cbmc found)"
fi

# 7. The synthetic sample session: from device recordings to a session file.
if python3 -I -B test_fusion.py > "$work/fusion.out" 2>&1 \
   && grep -q '^RESULT: all tests pass$' "$work/fusion.out"; then
    pass "sample session: $(grep -c '^PASS' "$work/fusion.out") tests of the session file (T7, T8, T9, parts of T11 and T12, and rules S3, S6, S12, S18, S21, F6 and F8, without the lock)"
else
    bad "sample session"; cat "$work/fusion.out"
fi

echo
if [ "$fail" = 0 ] && [ "$skipped" = 0 ]; then
    echo "ALL CHECKS PASSED"
elif [ "$fail" = 0 ]; then
    echo "NO CHECK FAILED, BUT SOME WERE SKIPPED"
else
    echo "AT LEAST ONE CHECK FAILED"
fi
exit "$fail"
