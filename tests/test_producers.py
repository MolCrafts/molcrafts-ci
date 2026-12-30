from __future__ import annotations

import json

import pytest

from molcrafts_ci.producers import (
    MAX_UNCOVERED_PER_FILE,
    github_source,
    read_cargo_test,
    read_coverage_py,
    read_junit,
    read_lcov,
)


class TestTestsFromJunit:
    @pytest.mark.parametrize(
        "body", ["<unrelated/>", "<unrelated><testsuite tests='1'/></unrelated>"]
    )
    def test_rejects_unrelated_xml(self, tmp_path, body) -> None:
        path = tmp_path / "junit.xml"
        path.write_text(body, encoding="utf-8")
        with pytest.raises(ValueError, match="JUnit"):
            read_junit(path)

    def test_accepts_an_empty_test_run(self, tmp_path) -> None:
        path = tmp_path / "junit.xml"
        path.write_text("<testsuites/>", encoding="utf-8")
        assert read_junit(path) == {"passed": 0, "failed": 0, "skipped": 0}

    def test_counts_a_single_suite(self, tmp_path) -> None:
        path = tmp_path / "junit.xml"
        path.write_text(
            '<testsuite tests="10" failures="2" errors="1" skipped="3"/>',
            encoding="utf-8",
        )
        assert read_junit(path) == {"passed": 4, "failed": 3, "skipped": 3}

    def test_sums_nested_suites(self, tmp_path) -> None:
        """A document wrapped in <testsuites>, which some reporters emit."""
        path = tmp_path / "junit.xml"
        path.write_text(
            "<testsuites>"
            '<testsuite tests="5" failures="1" errors="0" skipped="0"/>'
            '<testsuite tests="3" failures="0" errors="0" skipped="1"/>'
            "</testsuites>",
            encoding="utf-8",
        )
        assert read_junit(path) == {"passed": 6, "failed": 1, "skipped": 1}

    def test_tolerates_missing_attributes(self, tmp_path) -> None:
        path = tmp_path / "junit.xml"
        path.write_text('<testsuite tests="4"/>', encoding="utf-8")
        assert read_junit(path) == {"passed": 4, "failed": 0, "skipped": 0}


class TestTestsFromCargoTest:
    def test_sums_every_target_and_maps_ignored_to_skipped(self, tmp_path) -> None:
        path = tmp_path / "cargo-test.log"
        path.write_text(
            "\n".join(
                [
                    "running 3 tests",
                    "test a ... ok",
                    "test result: ok. 2 passed; 0 failed; 1 ignored; 0 measured",
                    "test result: FAILED. 1 passed; 1 failed; 0 ignored; 0 measured",
                ]
            ),
            encoding="utf-8",
        )
        assert read_cargo_test(path) == {"passed": 3, "failed": 1, "skipped": 1}

    def test_reads_a_colored_summary(self, tmp_path) -> None:
        path = tmp_path / "cargo-test.log"
        path.write_text(
            "test result: \x1b[32mok\x1b[0m. 4 passed; 0 failed; 0 ignored;\n",
            encoding="utf-8",
        )
        assert read_cargo_test(path) == {"passed": 4, "failed": 0, "skipped": 0}

    def test_refuses_a_log_with_no_summary(self, tmp_path) -> None:
        path = tmp_path / "cargo-test.log"
        path.write_text("compiling\n", encoding="utf-8")
        with pytest.raises(ValueError, match="no cargo test summary"):
            read_cargo_test(path)


class TestCoverageFromCoveragePy:
    @pytest.mark.parametrize("body", [{}, {"totals": {}, "files": {}}, {"totals": {}}])
    def test_rejects_unrelated_json(self, tmp_path, body) -> None:
        path = tmp_path / "coverage.json"
        path.write_text(json.dumps(body), encoding="utf-8")
        with pytest.raises(ValueError, match="coverage.py"):
            read_coverage_py(path)

    def test_accepts_zero_measured_statements(self, tmp_path) -> None:
        path = tmp_path / "coverage.json"
        path.write_text(
            json.dumps(
                {
                    "totals": {"covered_lines": 0, "num_statements": 0},
                    "files": {},
                }
            ),
            encoding="utf-8",
        )
        assert read_coverage_py(path) == {"totals": {}, "files": []}

    def test_reads_totals_and_files(self, tmp_path) -> None:
        path = tmp_path / "coverage.json"
        path.write_text(
            json.dumps(
                {
                    "totals": {
                        "covered_lines": 7,
                        "num_statements": 8,
                        # (7 + 3) / (8 + 10): the blend, not the line coverage.
                        "percent_covered": 55.555,
                        "num_branches": 10,
                        "covered_branches": 3,
                    },
                    "files": {
                        "pkg/b.py": {
                            "summary": {"covered_lines": 3, "num_statements": 4},
                            "missing_lines": [3],
                        },
                        "pkg/a.py": {
                            "summary": {"covered_lines": 4, "num_statements": 4},
                            "missing_lines": [],
                        },
                    },
                }
            ),
            encoding="utf-8",
        )
        out = read_coverage_py(path)

        assert out["totals"] == {"lines": 87.5, "branches": 30.0}
        assert [(f["path"], f["lines"]) for f in out["files"]] == [
            ("pkg/a.py", 100.0),
            ("pkg/b.py", 75.0),
        ]

    def test_omits_branches_when_not_measured(self, tmp_path) -> None:
        """Without --cov-branch there are no branches; reporting 0% would be a lie."""
        path = tmp_path / "coverage.json"
        path.write_text(
            json.dumps(
                {
                    "totals": {"covered_lines": 1, "num_statements": 2, "num_branches": 0},
                    "files": {},
                }
            ),
            encoding="utf-8",
        )
        assert read_coverage_py(path)["totals"] == {"lines": 50.0}


LCOV = """SF:src/a.rs
FNF:2
FNH:1
DA:1,1
DA:2,0
DA:3,0
LF:3
LH:1
BRF:4
BRH:2
end_of_record
SF:src/b.rs
FNF:2
FNH:2
DA:1,1
LF:1
LH:1
BRF:0
BRH:0
end_of_record
"""


class TestCoverageFromLcov:
    @pytest.mark.parametrize(
        "body",
        [
            "",
            "not an LCOV report",
            "SF:a.rs\nLF:2\nLH:1\n",
            "SF:a.rs\nLF:2\nLH:1\nSF:b.rs\nLF:0\nLH:0\nend_of_record\n",
        ],
    )
    def test_rejects_unrecognised_or_truncated_reports(self, tmp_path, body) -> None:
        path = tmp_path / "lcov.info"
        path.write_text(body, encoding="utf-8")
        with pytest.raises(ValueError, match="LCOV"):
            read_lcov(path)

    def test_accepts_a_file_with_zero_measured_lines(self, tmp_path) -> None:
        path = tmp_path / "lcov.info"
        path.write_text("SF:empty.rs\nLF:0\nLH:0\nend_of_record\n", encoding="utf-8")
        assert read_lcov(path)["totals"] == {}
        assert read_lcov(path)["files"][0]["path"] == "empty.rs"

    def test_sums_totals_across_files(self, tmp_path) -> None:
        path = tmp_path / "lcov.info"
        path.write_text(LCOV, encoding="utf-8")
        out = read_lcov(path)

        # lines 2/4, branches 2/4, functions 3/4
        assert out["totals"] == {"lines": 50.0, "branches": 50.0, "functions": 75.0}

    def test_collects_uncovered_lines_per_file(self, tmp_path) -> None:
        path = tmp_path / "lcov.info"
        path.write_text(LCOV, encoding="utf-8")
        files = {f["path"]: f for f in read_lcov(path)["files"]}

        assert files["src/a.rs"]["uncovered"] == [2, 3]
        assert files["src/a.rs"]["lines"] == pytest.approx(33.3)
        assert files["src/b.rs"]["uncovered"] == []

    def test_caps_uncovered_lines_and_says_so(self, tmp_path) -> None:
        """A truncated list must not read as a complete one."""
        count = MAX_UNCOVERED_PER_FILE + 50
        body = "\n".join(f"DA:{n},0" for n in range(1, count + 1))
        path = tmp_path / "lcov.info"
        path.write_text(f"SF:src/big.rs\n{body}\nLF:{count}\nLH:0\nend_of_record\n", "utf-8")

        entry = read_lcov(path)["files"][0]
        assert len(entry["uncovered"]) == MAX_UNCOVERED_PER_FILE
        assert entry["uncovered_total"] == count

    def test_leaves_a_short_list_unlabelled(self, tmp_path) -> None:
        path = tmp_path / "lcov.info"
        path.write_text("SF:src/a.rs\nDA:1,0\nLF:1\nLH:0\nend_of_record\n", encoding="utf-8")

        assert "uncovered_total" not in read_lcov(path)["files"][0]

    def test_relativises_build_paths(self, tmp_path) -> None:
        """cargo-llvm-cov writes absolute paths; a snapshot should carry repo paths."""
        root = tmp_path / "checkout"
        root.mkdir()
        path = tmp_path / "lcov.info"
        path.write_text(
            f"SF:{root}/molrs/src/a.rs\nDA:1,1\nLF:1\nLH:1\nend_of_record\n",
            encoding="utf-8",
        )

        assert read_lcov(path, source_root=root)["files"][0]["path"] == "molrs/src/a.rs"

    def test_keeps_a_path_outside_the_source_root(self, tmp_path) -> None:
        """A dependency compiled from the cargo registry is not under the checkout."""
        path = tmp_path / "lcov.info"
        path.write_text("SF:/opt/registry/dep.rs\nLF:1\nLH:1\nend_of_record\n", encoding="utf-8")

        assert read_lcov(path, source_root=tmp_path / "checkout")["files"][0]["path"] == (
            "/opt/registry/dep.rs"
        )


class TestGithubSource:
    def test_refuses_a_tracked_snapshot_without_a_commit(self, monkeypatch) -> None:
        monkeypatch.delenv("GITHUB_SHA", raising=False)
        with pytest.raises(ValueError, match="GITHUB_SHA"):
            github_source(require_commit=True)

    def test_reads_the_actions_environment(self, monkeypatch) -> None:
        monkeypatch.setenv("GITHUB_SHA", "abc123")
        monkeypatch.setenv("GITHUB_REPOSITORY", "MolCrafts/molrs")
        monkeypatch.setenv("GITHUB_RUN_ID", "42")
        source = github_source(require_commit=True)

        assert source.repository == "MolCrafts/molrs"
        assert source.commit == "abc123"
        assert source.workflow_run == 42


def test_a_file_without_code_has_no_line_coverage(tmp_path) -> None:
    """Zero of zero is not 0%: the dashboard would show it as untested."""
    python = tmp_path / "coverage.json"
    empty = {"summary": {"covered_lines": 0, "num_statements": 0}, "missing_lines": []}
    untested = {"summary": {"covered_lines": 0, "num_statements": 2}, "missing_lines": [1, 2]}
    totals = {"covered_lines": 0, "num_statements": 2}
    python.write_text(json.dumps({"totals": totals, "files": {"a.py": empty, "b.py": untested}}))
    rust = tmp_path / "lcov.info"
    rust.write_text(
        "SF:a.py\nLF:0\nLH:0\nend_of_record\nSF:b.py\nDA:1,0\nLF:2\nLH:0\nend_of_record\n"
    )
    for files in (read_coverage_py(python)["files"], read_lcov(rust)["files"]):
        assert "lines" not in files[0]
        assert files[1]["lines"] == 0.0
