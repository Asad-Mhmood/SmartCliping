# Evaluation Plan

## Gold Set Construction

Create 10 labeled videos following this process:

1. Run the full pipeline on the video.
2. Open the review screen and read each candidate transcript carefully.
3. Label each candidate via `/evaluation` with one of:
   - `standalone` — a new viewer would understand and enjoy it without the source video.
   - `context_dependent` — requires information from earlier in the video.
   - `weak` — self-contained but low value or poor hook.
4. Write brief notes explaining the label.
5. Mark `hard_case = true` for clips that:
   - Open with a pronoun ("He always", "They said")
   - Use "as I mentioned", "earlier", "that framework" with no prior definition
   - Start mid-story

Target: 5–10 clips per video, at least 2 hard cases per video.

## Running Evaluation

```bash
python packages/eval/run_eval.py --all --baseline
```

This prints:

| Metric | Agent | Baseline | Delta |
|--------|-------|----------|-------|
| standalone_approval_rate | | | |
| top5_precision | | | |
| context_dependency_rate | | | |
| duplicate_topic_rate | | | |

The baseline uses fixed 60-second windows with no topic segmentation or critic.

## Failure Case Analysis

For each failure (a clip the agent selected that a human labelled `context_dependent`):

1. What unresolved reference did the clip contain?
2. Did the scorer flag it in `missing_context`?
3. Did the critic's verdict match? If not, why did the critic miss it?
4. What change to the prompt, boundary algorithm, or rubric would fix it?

Include at least two failure cases in the README with this analysis.
