# ANZ Job Ads: source and rollover
The R workflow retrieves the most recent Job Advertisements release from the
official ANZ newsroom archive, reads the Australian seasonally adjusted index
from its workbook, and records the publication date, source URLs, SHA-256 and
recent revisions alongside the CSV. New observations use their observed dates
in both models. v2 also reverses recorded seasonal revisions for older cutoffs.
The normal publication lags and v3 freshness limit stay in force otherwise.

Monday morning runs v2 then dispatches v3 against the committed inputs. A
Monday afternoon probe reruns both only when ANZ has a newer input. The
quarterly v3 refit is unchanged. For the Monday repair, a vetted commit to the
ANZ release ledger also triggers the paired run. A source failure must not
produce synthetic or silently substituted data. A refusal is deployed as such,
with a failed workflow status and the existing pipeline alert.

The two pages withhold year-on-year growth if a payload with an explicit GDP
anchor no longer matches the committed ABS levels; growth can legitimately
be negative. Only the paired workflow deploys routine combined-model updates.
