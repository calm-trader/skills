# Guard proofs

A guard counts only when its test has been seen to fail. For each one: the break, and what failed.

| Guard | Break | Failed | Date |
|---|---|---|---|
| `limits.check_daily` | `>` changed to `<` | `test_a_batch_over_the_limit_is_refused`, `test_the_second_batch_of_a_day` | 2026-08-20 |
| `limits.check_two_people` | condition replaced with `False` | `test_two_people` | 2026-08-20 |
| `timesheet.read`, no pay | `cents <= 0` changed to `cents < 0` | `test_refuses_a_line_with_no_worker_or_no_pay` | 2026-08-21 |
