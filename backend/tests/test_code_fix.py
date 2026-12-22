import pytest

from app.services.code_fix_service import CodeFixService


service = CodeFixService()
SOURCE = "# reports\r\ndef report(total, days):\r\n    return total / days  # daily\r\n\r\ndef helper():\r\n    return 7"


@pytest.mark.parametrize("mode", ["custom", "submitted", "preset"])
def test_division_preserves_source_and_ignores_mismatched_preset(mode):
    result = service.generate(dict(
        input_mode=mode, preset_id="python-null", language="Python",
        title="Report generation", description="Daily totals", original_code=SOURCE,
        error_message="ZeroDivisionError: division by zero",
    ))
    assert result["original_code"] == SOURCE
    assert result["defect_type"] == "ZeroDivisionError"
    assert result["corrected_code"] == SOURCE.replace(
        "total / days", "(total / days if days != 0 else None)"
    )
    assert "days" in result["explanation"]
    assert "days" in result["validation_steps"][0]
    assert "+    return (total / days if days != 0 else None)  # daily\n" in result["unified_diff"]
    assert "get_display_name" not in str(result)
    assert not service.accepts_provider_code("Python", SOURCE, "def get_display_name(profile): return profile.name")


def test_all_presets_require_their_own_source():
    for item in service.list_presets():
        request = dict(input_mode="preset", preset_id=item["id"], language=item["language"])
        result = service.generate({**request, "original_code": item["original_code"]})
        assert result["corrected_code"] == item["corrected_code"]
        assert result["unified_diff"].startswith("--- before\n+++ after\n@@")
        for source in ("", "unrelated source"):
            assert not service.generate({**request, "original_code": source})["corrected_code"]


@pytest.mark.parametrize("source", [
    "", "def problem(:", "print('zero validation null')", "x = 1 / 0",
    "x = a / b\ny = c / d", "x = 5 / next_value()", "x = 'abc %s' % name",
])
def test_unsupported_source_has_no_destructive_diff(source):
    result = service.generate(dict(language="Python", error_message="ZeroDivisionError", original_code=source))
    assert result["status"] == "insufficient_evidence"
    assert result["original_code"] == source
    assert not result["corrected_code"] and not result["unified_diff"]


def test_line_number_selects_only_failing_operation():
    result = service.generate(dict(language="Python", title="division by zero", line_number=2,
                                   original_code="x = a / b\ny = c / len(items)"))
    assert result["corrected_code"] == "x = a / b\ny = (c / len(items) if len(items) != 0 else None)"


def test_diff_boundaries():
    diff = service.generate_diff("old", "new")
    assert diff.splitlines()[3:] == ["-old", "\\ No newline at end of file", "+new", "\\ No newline at end of file"]
    assert service.generate_diff("a\r\n", "b\r\n").endswith("-a\n+b\n")
    assert service.generate_diff("same", "same") == ""
