# The online shop was down for 37 minutes

**What happened.** On 14 November, customers could not open the shop from about 22:11 to 22:48. No request was answered in that time.

**Cause.** A new version of the shop (4.2) had gone online shortly before. It opened a new line to our database for every product picture and did not close it again. After a few minutes all lines were taken, and the shop could no longer read any data.

**What was done.** The team went back to the previous version (4.1), and the shop worked again at once. This took longer than necessary because the password for the tool was not at hand.

**What we do not know yet.** How many orders were lost.

**Next steps**

| What | Who | When |
|---|---|---|
| Estimate the lost orders by comparing with last week | Nour | Monday |
| Correct version 4.2 and add an automatic check for this mistake | Leila | before Wednesday |
| Keep the password where everybody on duty finds it | Karim | next day |
