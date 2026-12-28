# Can patients.csv be trusted?

The file has 124 rows for 120 patients. These problems come first, because they would silently give wrong results:

1. **Weights that are far too high: 3 rows.** They are between 158 and 190, while all others look normal. They may have been entered in pounds. *Ask or weigh again; do not simply convert them.*
2. **Dates of birth in the future: 2 rows.** They say 2062. Probably 1962 was meant. *Check with the patient's papers.*
3. **Patients that appear twice: 4.** The rows are identical, so each average counts these people double. *Delete the second copy, and find out how it got in.*
4. **Dates of the last visit written in two ways: about 12 rows.** Most are written like 2026-05-03, these like 03/05/2026. A program may read them as 5 March, or sort them wrongly. *Agree on one way, and change these rows.*
5. **Missing weights: 7 rows.** The field is empty. *Add them at the next visit, and never treat them as 0.*

I found nothing wrong with the patient numbers or the sex: all are filled in, and only f and m appear.

I have not changed the file.

**The file should not be used for calculations until at least the first four points are settled.** After that it is good enough for simple statistics, if the missing weights are left out.
