# Accessibility

This project is a command line tool and its source. We want everyone to be able to run it and read its output.

## The command line output

- Every result is plain text. No information is carried by colour alone, so the output reads the same in a screen reader, a plain terminal, or a log file.
- Pass and fail are always spelled out in words ("verdict: SHIP", "DO NOT TRUST THE JUDGE YET"), alongside the exit code, so a script and a person read the same thing.
- Tables are aligned with spaces, not tabs, and use short headers that a screen reader announces cleanly.
- The exit code says the outcome (0 pass, 1 the bar was missed, 2 a problem with the input) so the tool works in automation without anyone needing to read the screen.
- Error messages name the file, the row and what to fix, in one line.

## The output images in the README

The images on the repository's front page are pictures of a real run. The same text is in the code blocks next to them and in the samples, so nothing is only in an image. Each image has descriptive alt text.

## The newsletter and the blog

The editions are published at [anupsahoo.github.io](https://anupsahoo.github.io), built to meet WCAG 2.1 AA: text alternatives for images, headings in order, colour contrast checked, and every interactive step reachable by keyboard. If a page does not work for you, please tell us (see below).

## Found a barrier?

Open an [issue](https://github.com/anupsahoo/trust-layer/issues/new/choose) and say what blocked you and the assistive technology you use. Accessibility problems are treated as bugs.
