# govid-validators

Offline format checks for four US government identifiers that show up in healthcare, government contracting and trucking data:

| ID | Issued by | What is checked |
|---|---|---|
| **NPI** (National Provider Identifier) | CMS / NPPES | 10 digits, starts with 1 or 2, Luhn check digit computed over the `80840` prefix as CMS specifies |
| **CAGE / NCAGE** code | DLA (US), NATO codification bureaus (other countries) | 5 letters and digits, no `I` or `O`; US codes start and end with a digit, NCAGE codes start with a letter |
| **UEI** (Unique Entity ID) | SAM.gov / GSA | 12 letters and digits, no `I` or `O`, does not start with 0, no run of 9 digits |
| **USDOT** number | FMCSA | 1 to 8 digits, greater than zero; `USDOT`, `DOT#` and `USDOT No.` prefixes and leading zeros are stripped |

Pure Python, standard library only, Python 3.8 or newer. Nothing is sent over the network: a value that passes is well formed, which catches typos and pasted garbage before you store it or query a registry with it. It does not tell you whether the number was ever issued or is still active.

## Install

```bash
pip install govid-validators
```

## Python

```python
from govid_validators import validate_npi, validate_cage, validate_uei, validate_usdot, detect

validate_npi("1234567893").valid        # True, the example number from the CMS spec
validate_npi("1234567890").errors       # ['check digit is 0, expected 3']
validate_cage("81205").info             # {'type': 'US CAGE'}
validate_cage("1ABCD").errors           # ['US CAGE codes start and end with a digit; NCAGE codes start with a letter']
validate_uei("A123456789BC").errors     # ['UEI never contains 9 digits in a row']
validate_usdot("USDOT No. 0123456").value  # '123456'

if validate_npi(user_input):           # results are truthy when valid
    ...

[r.kind for r in detect("81205")]      # ['cage', 'usdot'], a short number fits both
```

Every function returns a `Result` with `kind`, `input`, `value` (cleaned and upper cased), `valid`, `errors` and `info`. `Result.to_dict()` gives a plain dict for JSON.

`npi_check_digit("123456789")` returns the check digit for the first nine digits, which is handy for generating test fixtures.

`validate_usdot(x, max_value=...)` lets you reject numbers above the highest USDOT number you expect, for example the largest one in your latest FMCSA census file.

## Command line

```bash
govid-validate npi 1234567893 1234567890
govid-validate cage 81205 K1234 1IO02
govid-validate auto 1245319599 J7M9HPTGJ1S9 "USDOT 1234567"
govid-validate npi --csv providers.csv --column npi --invalid-only
govid-validate uei --json - < ueis.txt
```

```
ok   npi    1234567893
BAD  npi    1234567890       check digit is 0, expected 3
2 checked, 1 invalid
```

The exit code is 1 when any value is invalid, so it works as a data check in CI or a pre-import script.

## How the NPI check digit works

CMS uses the Luhn formula from ISO/IEC 7812 with the card issuer prefix `80840` placed in front of the 9 digit identifier. Starting from the rightmost of the 9 digits, every other digit is doubled (subtract 9 from results above 9), all digits including the prefix are added, and the check digit is what brings the total up to the next multiple of 10. Adding the prefix is the same as adding a constant 24 to the Luhn sum of the 9 digits alone. A 15 digit value that starts with `80840` (the card form) is also accepted.

## What about the UEI check character

The 12th character of a UEI is a check character, but GSA has not published the formula. This package checks the documented shape only. If you need to know whether a UEI belongs to a registered entity, look it up in SAM.gov.

## Looking the numbers up

Validation tells you the value is well formed. To see who it belongs to, these free lookups use the public registry data:

- NPI: [NPIPulse](https://npipulse.com/?utm_source=github&utm_campaign=govid-validators), provider profiles from the NPPES file, for example [npipulse.com/npi/1245319599/](https://npipulse.com/npi/1245319599/?utm_source=github&utm_campaign=govid-validators)
- CAGE and UEI: [CAGELookup](https://cagelookup.com/?utm_source=github&utm_campaign=govid-validators), SAM.gov entity records by CAGE code, for example [cagelookup.com/cage/81205/](https://cagelookup.com/cage/81205/?utm_source=github&utm_campaign=govid-validators)
- USDOT: [USDOTRadar](https://usdotradar.com/?utm_source=github&utm_campaign=govid-validators), FMCSA carrier records by USDOT number

## Tests

```bash
python -m unittest discover -s tests
```

## License

MIT
