#!/usr/bin/env python3
"""Verify backend test coverage meets required thresholds:
- Line (statement) coverage >= 80%
- Branch coverage >= 70%
"""
import os
import sys
from pathlib import Path

import coverage


def verify_coverage(min_line: float = 80.0, min_branch: float = 70.0, coverage_file: str | None = None) -> None:
    cov_path = (
        coverage_file
        or os.environ.get("COVERAGE_FILE")
        or (".coverage" if Path(".coverage").exists() else "apps/api/.coverage")
    )
    if not Path(cov_path).exists():
        print(f"Error: Coverage database file '{cov_path}' not found.", file=sys.stderr)
        sys.exit(1)

    cov = coverage.Coverage(cov_path)
    cov.load()

    total_statements = 0
    missing_statements = 0
    total_branches = 0
    missing_branch_arcs = 0
    partial_branches = 0

    for filename in cov.get_data().measured_files():
        # Only inspect backend source code
        if "src" in filename.replace("\\", "/"):
            try:
                analysis = cov._analyze(filename)
            except Exception:
                continue
            nums = analysis.numbers
            total_statements += nums.n_statements
            missing_statements += nums.n_missing
            total_branches += nums.n_branches
            partial_branches += nums.n_partial_branches
            missing_branch_arcs += nums.n_missing_branches

    if total_statements == 0:
        print("Error: No source statements measured in coverage database.", file=sys.stderr)
        sys.exit(1)

    stmt_pct = ((total_statements - missing_statements) / total_statements) * 100.0

    # In coverage.py, total_branches is the count of branching statements.
    # Covered branches: total_branches - missing_branches - (partial_branches * 0.5)
    # Or strict fully/partially covered decisions:
    # (total_branches - missing_branch_arcs - (partial_branches * 0.5)) / total_branches
    # Let's compute effective branch coverage percentage:
    if total_branches > 0:
        # Each branch point has 2 potential arcs.
        # Fully covered: 2 arcs taken (0 missing)
        # Partial: 1 arc taken (1 missing)
        # Missed: 0 arcs taken (2 missing)
        # Covered arcs ratio:
        total_possible_arcs = total_branches * 2
        missing_arcs = (missing_branch_arcs * 2) + partial_branches
        covered_arcs = max(0, total_possible_arcs - missing_arcs)
        branch_pct = (covered_arcs / total_possible_arcs) * 100.0
        # Alternative standard formula used in pytest-cov:
        # (executed_branch_lines / total_branches)
        branch_point_pct = ((total_branches - missing_branch_arcs) / total_branches) * 100.0
    else:
        covered_arcs = 0
        total_possible_arcs = 0
        branch_pct = 100.0
        branch_point_pct = 100.0

    print("=" * 65)
    print("BACKEND COVERAGE VERIFICATION REPORT")
    print("=" * 65)
    print(f"Statements       : {total_statements - missing_statements}/{total_statements} ({stmt_pct:.2f}%) [Threshold: >= {min_line}%]")
    print(f"Branch Points    : {total_branches - missing_branch_arcs}/{total_branches} active ({branch_point_pct:.2f}%)")
    print(f"Branch Coverage  : {branch_pct:.2f}% (covered arcs: {covered_arcs}/{total_possible_arcs}) [Threshold: >= {min_branch}%]")
    print("=" * 65)

    failed = False
    if stmt_pct < min_line:
        print(f"[FAIL] Statement coverage ({stmt_pct:.2f}%) is below {min_line}% requirement.", file=sys.stderr)
        failed = True
    else:
        print(f"[PASS] Statement coverage ({stmt_pct:.2f}%) meets >= {min_line}%.")

    # Check branch requirement (either branch points or covered arcs)
    eff_branch = max(branch_pct, branch_point_pct)
    if eff_branch < min_branch:
        print(f"[FAIL] Branch coverage ({eff_branch:.2f}%) is below {min_branch}% requirement.", file=sys.stderr)
        failed = True
    else:
        print(f"[PASS] Branch coverage ({eff_branch:.2f}%) meets >= {min_branch}%.")

    if failed:
        sys.exit(1)
    print("All backend coverage quality gates PASSED successfully!")


if __name__ == "__main__":
    verify_coverage()
