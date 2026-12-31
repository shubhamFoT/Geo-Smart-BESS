# Scope of validation

* Direct software checks cover energy and accounting invariants, retained holdout and study replay. [History](reports/v4_5/science.md) records prior test results.
* Independent numerical comparison in tests/test_evidence46.py shares pvlib solar position and archive data but reconstructs transposition, temperature, DC and AC algebra separately. Network checks reconstruct injections with a separate complex-power solver on identical hypothetical circuits.
* Methodological comparisons with Jeong and Thurner are described in [methods](METHODOLOGY.md). The SAM comparison reproduces only a thermal integration method, without running SAM. Solar coefficients, battery fade and thermal limits are model inputs. Their empirical validity remains unresolved.
* Required field evidence includes synchronized meters, weather, account diagrams, inverter data, tariffs, schedules, independent seasons and service outcomes. Software verification cannot replace a controlled pilot.
