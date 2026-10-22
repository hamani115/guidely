import re


def get_answer_units(
    answer: str,
) -> list[str]:
    units = []

    for line in answer.splitlines():
        line = line.strip()

        if not line:
            continue

        # Ignore introductory headings such as:
        # "The objectives are:"
        if line.endswith(":"):
            continue

        # Ignore very short formatting lines.
        if len(line.split()) < 5:
            continue

        units.append(line)

    return units


def has_valid_reference(
    unit: str,
    source_count: int,
) -> bool:
    references = re.findall(
        r"\[(\d+)\]",
        unit,
    )

    if not references:
        return False

    return any(1 <= int(reference) <= source_count for reference in references)


def calculate_reference_coverage(
    answer: str,
    source_count: int,
) -> float:
    units = get_answer_units(answer)

    if not units:
        return 0.0

    covered_units = sum(
        1
        for unit in units
        if has_valid_reference(
            unit,
            source_count,
        )
    )

    return covered_units / len(units)
