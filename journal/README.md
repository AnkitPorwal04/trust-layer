# The Trust Layer Journal

Each edition, rewritten as a short paper: the theory behind the check, the story that shows the failure,
the experiment anyone can rerun, the check in the tool, and its limits. Volume 1 covers editions 16 to 23.

Every number in a chapter must come from a script in `editions/` or from `trustlayer-evals`, run on the
data in this repo. A number that cannot be rerun does not go in.

```bash
python3 journal/build.py vol-1 --out ~/journal-vol-1.md   # one file, chapters in order
```

`template.md` is the shape of every chapter. `vol-1/toc.json` lists the chapters; a chapter not written
yet is built as its title, its edition and a note that it is still to come.
