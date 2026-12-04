# "Stuck somewhere?" — check-in email for trials that haven't started (draft, 4 Dec)

Inspired by a founder check-in email from another SaaS. **Not built yet.**

## Where it fits (no extra email)

The trial already gets a personal email from Fabrice on **day 1** ("A quick question": what do you need it for?)
and one on **expired day 21** ("What stopped you?"). This one fills the gap between them, for people who have done nothing yet.

| Day | Today | With this email |
|---|---|---|
| 0 | welcome | welcome |
| 1 | personal "A quick question" | same |
| 2 | step_a | same |
| **4** | **step_b** (re-asks the first pending step) | **`stuck` instead of step_b, if at most 1 of 5 steps is done** |
| 6 | step_c | same |
| 8 | wrapup | same |
| 10, 13 | four_days, last_day | same |
| exp. 0, 7, 21 | ended, missing, why | same |

- **It replaces step_b. It is not an extra email.** Someone who has done nothing would get a third "do step 1" email on day 4. A real question from Fabrice works better there. The total number of emails stays the same, and the 20-hour gap rule is untouched.
- **Who gets it:** accounts with at most 1 of 5 setup steps done on day 4. The company profile alone takes five minutes, so having only that done still counts as not started. Everyone else gets step_b as today.
- **Different from the day-1 email:** day 1 asks *what for*, while this one asks *what's in the way* and offers help. The subject, the opening and the closing line are all different.
- **Known gap:** replies go to Fabrice's inbox, so the system can't tell who already answered the day-1 email. If you're already in a conversation with someone, this email will still go out. If that matters, add a "replied" flag to the back office and skip `stuck` when it's set.
- **Format:** plain text, `PERSONAL_SENDER`, no footer, the same as the day-1 email. The stop link still stops it. u/vous form, matching the other emails.

---

## EN

**Subject:** Stuck somewhere?

> Hello,
>
> You started your RECOSA trial a few days ago, but the setup hasn't really got going yet. That happens a lot, and I'd like to know what's in the way:
>
> - no time right now,
> - not sure where to start, or which regulations apply to you,
> - something you need that RECOSA doesn't do,
> - or something that didn't work.
>
> One line in reply is enough. If it's easier, we can also have a 15-minute call: we fill in your company profile together, and you have the base everything else builds on. Just reply "call" and I'll suggest a time.
>
> Your trial has {days} days left.
>
> Fabrice
> Founder, RECOSA
> recosa.eu

## NL

**Onderwerp:** Ergens vastgelopen?

> Hallo,
>
> U bent enkele dagen geleden uw proefperiode van RECOSA gestart, maar de opstart is nog niet echt op gang gekomen. Dat gebeurt vaak, en ik wil graag weten wat u tegenhoudt:
>
> - nu geen tijd,
> - niet zeker waar te beginnen, of welke regelgeving op u van toepassing is,
> - iets wat u nodig hebt en RECOSA niet doet,
> - of iets wat niet werkte.
>
> Eén regel als antwoord volstaat. Als dat makkelijker is, kunnen we ook een kwartiertje bellen: dan vullen we samen uw bedrijfsprofiel in, en hebt u de basis waarop al de rest voortbouwt. Antwoord gewoon "bellen" en ik stel een moment voor.
>
> Uw proefperiode loopt nog {days} dagen.
>
> Fabrice
> Oprichter, RECOSA
> recosa.eu

## FR

**Objet :** Un point de blocage ?

> Bonjour,
>
> Vous avez commencé votre essai de RECOSA il y a quelques jours, mais la mise en place n'a pas encore vraiment démarré. C'est fréquent, et j'aimerais savoir ce qui vous freine :
>
> - pas le temps pour l'instant,
> - vous ne savez pas par où commencer, ni quelles réglementations s'appliquent à vous,
> - il vous manque quelque chose que RECOSA ne fait pas,
> - ou quelque chose n'a pas fonctionné.
>
> Une ligne en réponse suffit. Si c'est plus simple, on peut aussi s'appeler un quart d'heure : nous remplissons ensemble le profil de votre entreprise, et vous avez la base sur laquelle tout le reste s'appuie. Répondez simplement « appel » et je vous propose un moment.
>
> Il vous reste {days} jours d'essai.
>
> Fabrice
> Fondateur, RECOSA
> recosa.eu

---

## To build it (once approved)

- `onboarding.py`: on day 4, choose `stuck` instead of `step_b` when at most 1 step is done. Record it under the step_b slot so step_c still follows on day 6.
- `onboarding_emails.py`: add a `stuck` branch, plain text, `PERSONAL_SENDER`, with `{days}` filled from `days_left`.
- `i18n/nl.json`, `i18n/fr.json`: add the strings above.
- Tests in `test_onboarding.py`: day 4 with 0 or 1 steps done → stuck; with 2 or more → step_b; stuck never sent twice.
