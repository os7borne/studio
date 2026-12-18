# Spreadsheet functions

Studio sheets evaluate formulas with their own engine, so a sheet never runs code from a file you open. 48 functions are supported, listed below. This page is generated from the code that powers the formula suggestions in the editor.

| Function | Usage | What it does |
|---|---|---|
| `ABS` | `ABS(number)` | Removes the sign |
| `AND` | `AND(test1, [test2, ...])` | True when every test is true |
| `AVERAGE` | `AVERAGE(number1, [number2, ...])` | Mean of the numbers |
| `AVERAGEIF` | `AVERAGEIF(range, criteria, [average_range])` | Mean of the cells that meet a condition |
| `CONCAT` | `CONCAT(text1, [text2, ...])` | Joins text |
| `CONCATENATE` | `CONCATENATE(text1, [text2, ...])` | Joins text |
| `COUNT` | `COUNT(value1, [value2, ...])` | How many cells hold numbers |
| `COUNTA` | `COUNTA(value1, [value2, ...])` | How many cells are not empty |
| `COUNTIF` | `COUNTIF(range, criteria)` | Counts the cells that meet a condition |
| `DATE` | `DATE(year, month, day)` | Builds a date |
| `DAY` | `DAY(date)` | The day of a date |
| `IF` | `IF(test, if_true, [if_false])` | One result if the test is true, another if not |
| `IFERROR` | `IFERROR(value, if_error)` | A fallback when the value is an error |
| `IFNA` | `IFNA(value, if_na)` | A fallback when the value is #N/A |
| `INDEX` | `INDEX(range, row, [column])` | The cell at a row and column of a range |
| `INT` | `INT(number)` | Rounds down to a whole number |
| `ISBLANK` | `ISBLANK(value)` | True for an empty cell |
| `ISERROR` | `ISERROR(value)` | True for any error |
| `ISNA` | `ISNA(value)` | True for #N/A |
| `ISNUMBER` | `ISNUMBER(value)` | True for a number |
| `ISTEXT` | `ISTEXT(value)` | True for text |
| `LEFT` | `LEFT(text, [count])` | The first characters |
| `LEN` | `LEN(text)` | How many characters |
| `LOWER` | `LOWER(text)` | lower case |
| `MATCH` | `MATCH(key, range, [type])` | The position of a key in a range |
| `MAX` | `MAX(number1, [number2, ...])` | Largest number |
| `MID` | `MID(text, start, count)` | Characters from the middle |
| `MIN` | `MIN(number1, [number2, ...])` | Smallest number |
| `MOD` | `MOD(number, divisor)` | The remainder after dividing |
| `MONTH` | `MONTH(date)` | The month of a date |
| `NOT` | `NOT(test)` | Flips true and false |
| `OR` | `OR(test1, [test2, ...])` | True when any test is true |
| `POWER` | `POWER(number, power)` | Raises to a power (same as ^) |
| `PRODUCT` | `PRODUCT(number1, [number2, ...])` | Multiplies numbers |
| `RIGHT` | `RIGHT(text, [count])` | The last characters |
| `ROUND` | `ROUND(number, digits)` | Rounds to a number of decimals |
| `ROUNDDOWN` | `ROUNDDOWN(number, digits)` | Rounds towards zero |
| `ROUNDUP` | `ROUNDUP(number, digits)` | Rounds away from zero |
| `SQRT` | `SQRT(number)` | Square root |
| `SUM` | `SUM(number1, [number2, ...])` | Adds numbers and ranges |
| `SUMIF` | `SUMIF(range, criteria, [sum_range])` | Adds the cells that meet a condition |
| `TEXT` | `TEXT(value, format)` | A value as text in a number format |
| `TODAY` | `TODAY()` | Today's date |
| `TRIM` | `TRIM(text)` | Removes extra spaces |
| `UPPER` | `UPPER(text)` | UPPER CASE |
| `VALUE` | `VALUE(text)` | Text to a number |
| `VLOOKUP` | `VLOOKUP(key, range, column, [approximate])` | Finds a key in the first column and returns another column |
| `YEAR` | `YEAR(date)` | The year of a date |

## What is not supported yet

Studio is not a full Excel or Google Sheets replacement. Common functions that are **not** available today include: `SUMPRODUCT`, `SUMIFS`, `COUNTIFS`, `AVERAGEIFS`, `MEDIAN`, `XLOOKUP`, `HLOOKUP`, `NOW`, `CHOOSE`, `IFS`, `SWITCH`, `LARGE`, `SMALL`, `RANK`, `STDEV`, `NPV`, `IRR`, `PMT`, `EOMONTH`, `EDATE`, `SUBSTITUTE`, `FIND`, `SEARCH`, `UNIQUE`, `FILTER`, `SORT`.

A formula that uses an unsupported function is kept as typed and the cell shows `#NAME?`, so nothing is silently changed. When you import an Excel file, anything studio cannot carry over is listed in the import report.
