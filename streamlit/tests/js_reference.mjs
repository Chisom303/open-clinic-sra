// Reference results from the browser app's JavaScript engine, for tests/test_parity.py.
// Reads a JSON array of answer maps on stdin; writes scores and chart SVGs as JSON.
import { readFileSync } from 'node:fs';
import { loadContent } from '../../src/content.mjs';
import { scoreAssessment } from '../../src/scoring.mjs';
import { heatMap, timeline, areaBars } from '../../src/app/visuals.js';

const { sections, questions } = loadContent();
const live = questions.filter((q) => !q.retired);
const answerSets = JSON.parse(readFileSync(0, 'utf8'));

const out = answerSets.map((answers) => {
  const r = scoreAssessment(live, answers);
  return {
    result: r,
    heatMap: heatMap(r.findings),
    timeline: timeline(r.findings),
    areaBars: areaBars(sections.map(({ file, ...s }) => s), r.sections),
  };
});
process.stdout.write(JSON.stringify(out));
