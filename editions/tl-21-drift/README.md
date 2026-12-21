# The Trust Layer, edition 21
## My Agent Got Worse. My Score Did Not.

A seeded simulation. 250 test questions in five topics, once a week for 10 weeks. In week 4 the refund policy changes and the agent keeps the old answer. One team deletes questions that fail twice and reports an average. The other never touches the set and reads each topic with lab control rules.

```bash
python3 drift.py                      # on Windows: python drift.py
python3 drift.py --show freeze        # or slice, or rules
```

Standard library only, same numbers everywhere. The error rates are chosen by the author and sit at the top of the file.

On your own agent, from the repo root: `python3 check.py drift samples/scores.csv`, then swap in your CSV with the columns week, slice, passed.

`python3 drift.py --check` fails if the published numbers stop coming out of the code.
