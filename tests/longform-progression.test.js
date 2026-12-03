const assert = require('assert');
const progression = require('../modules/progression-defs.js');

assert.strictEqual(progression.VERSION, '0.2.0');
assert.strictEqual(progression.LEVEL_LIMITS.MAIN_STORY_TARGET, 130);
assert.strictEqual(progression.LEVEL_LIMITS.MASTERY_THRESHOLD, 131);
assert.strictEqual(progression.LEVEL_LIMITS.MASTER_ART_THRESHOLD, 150);
assert.strictEqual(progression.LEVEL_LIMITS.POSTGAME_WORLD_MAGIC_THRESHOLD, 150);
assert.strictEqual(progression.LEVEL_LIMITS.HARD_CAP, 175);

// Preserve current prototype thresholds.
assert.strictEqual(progression.getXPToNext(1), 50);
assert.strictEqual(progression.getXPToNext(2), 75);
assert.strictEqual(progression.getXPToNext(3), 112);
assert.strictEqual(progression.getXPToNext(4), 168);
assert.strictEqual(progression.getXPToNext(5), 253);

// Long-form curve must remain finite, increasing, and playable.
let previous = progression.getXPToNext(5);
for (let level = 6; level < progression.LEVEL_LIMITS.HARD_CAP; level++) {
  const next = progression.getXPToNext(level);
  assert(Number.isFinite(next), 'XP threshold must remain finite at level ' + level);
  assert(next >= previous, 'XP threshold regressed at level ' + level);
  assert(next < 20000, 'XP threshold became grind-scale excessive at level ' + level);
  previous = next;
}

assert.strictEqual(progression.getXPToNext(175), 0);
assert.strictEqual(progression.normalizeLevel(999), 175);
assert.strictEqual(progression.normalizeLevel(-10), 1);

assert.strictEqual(progression.getProgressionBand(1).id, 'foundation');
assert.strictEqual(progression.getProgressionBand(130).id, 'endgame');
assert.strictEqual(progression.getProgressionBand(131).id, 'mastery');
assert.strictEqual(progression.getProgressionBand(150).id, 'master');
assert.strictEqual(progression.getProgressionBand(175).id, 'capstone');

assert.strictEqual(progression.getMilestone(130).id, 'main_story_ceiling');
assert.strictEqual(progression.getMilestone(150).id, 'master_art_eligibility');
assert.strictEqual(progression.getMilestone(160).id, 'hidden_mastery');
assert.strictEqual(progression.getMilestone(175).id, 'level_cap');

const cumulative = (targetLevel) => {
  let total = 0;
  for (let level = 1; level < targetLevel; level++) {
    total += progression.getXPToNext(level);
  }
  return total;
};

const to130 = cumulative(130);
const to150 = cumulative(150);
const to175 = cumulative(175);
assert(to130 > 0 && to150 > to130 && to175 > to150);
assert(to175 < 2000000, 'total XP curve should stay bounded for a 175-level game');

console.log('Aetherwake long-form progression contract: PASS');
console.log(JSON.stringify({
  xpTo130: to130,
  xpTo150: to150,
  xpTo175: to175,
  level130Next: progression.getXPToNext(130),
  level150Next: progression.getXPToNext(150),
  level174Next: progression.getXPToNext(174),
}, null, 2));


// 2026-12-03 review-only First Wake pacing sensitivity study.
// Uses the actual historical XP function above. No runtime rewards, joins,
// skill permissions, saves, or Unreal gameplay are changed by this test.
const {createHash} = require('crypto');
const {readFileSync} = require('fs');
const curveBytes = readFileSync(require.resolve('../modules/progression-defs.js'));
const curveBlob = createHash('sha1')
  .update('blob ' + curveBytes.length + '\0').update(curveBytes).digest('hex');
assert.strictEqual(curveBlob, '645aa79e0e3396ee12b63eae75b4f907ad829165',
  'Historical reference curve drift: review the experiment before updating its pin');
const cap = progression.LEVEL_LIMITS.HARD_CAP;
const thresholds = Array.from({length: cap}, (_, index) => cumulative(index + 1));
const atLevel = xp => {
  assert(Number.isSafeInteger(xp) && xp >= 0, 'invalid lifetime XP');
  let level = 1;
  while (level < cap && thresholds[level] <= xp) level++;
  return level;
};
for (let level = 1; level <= cap; ++level) {
  assert.strictEqual(atLevel(thresholds[level-1]), level);
  if (level > 1) assert.strictEqual(atLevel(thresholds[level-1]-1), level-1);
}
assert.strictEqual(atLevel(Number.MAX_SAFE_INTEGER), cap);
for (const invalid of [-1, 0.5, NaN, Infinity, '405'])
  assert.throws(() => atLevel(invalid));
assert.deepStrictEqual([5,6,7,8,9,20,30,130,175].map(cumulative),
  [405,658,956,1301,1695,9400,22056,482391,904615]);

// Synthetic reward budgets only. Ionia's Level 5 remains proposed;
// Lyra's Level 7 is creator-selected. Story events are never level gated.
const simulate = ({solo,duo,post,optional,ioniaLevel=5,quest=225,
                    soloReward=30,duoReward=35,postReward=45,laterStory=220}) => {
  const commission = quest + solo * soloReward;
  const boarding = commission + duo * duoReward;
  const ioniaBoarding = cumulative(ioniaLevel) + duo * duoReward;
  const later = laterStory + post * postReward + optional;
  const ender = boarding + later;
  const ionia = ioniaBoarding + later;
  return {commission:atLevel(commission),boarding:atLevel(boarding),
    ender:atLevel(ender),ionia:atLevel(ionia),lyra:7,enderXP:ender,ioniaXP:ionia};
};
const scenarios = [
  ['avoidance',{solo:0,duo:0,post:0,optional:0},[3,3,5,5,7]],
  ['fast',{solo:2,duo:2,post:2,optional:0},[4,4,6,6,7]],
  ['typical',{solo:6,duo:3,post:7,optional:0},[5,5,7,7,7]],
  ['explorer',{solo:10,duo:6,post:7,optional:450},[5,6,9,8,7]],
  ['repeat-farming-stress',{solo:30,duo:15,post:20,optional:450},[7,8,12,10,7]]
];
const rows = scenarios.map(([name,input,expected]) => {
  const result = simulate(input);
  assert.deepStrictEqual([result.commission,result.boarding,result.ender,result.ionia,result.lyra],expected,name);
  return {name,...result};
});
// Exhaustive small grid (not observed frequencies or a probability distribution).
let cases=0, target=0, boardingFive=0, low=0, high=0;
for(let solo=0;solo<=12;solo++) for(let duo=0;duo<=8;duo++)
for(let post=0;post<=12;post++) for(const optional of [0,225,450])
for(const ioniaLevel of [4,5,6]) {
  const r=simulate({solo,duo,post,optional,ioniaLevel});
  cases++;
  if(r.boarding===5) boardingFive++;
  if(r.ender>=6 && r.ender<=9 && r.ionia>=6 && r.ionia<=9) target++;
  if(r.ender<6 || r.ionia<6) low++;
  if(r.ender>9 || r.ionia>9) high++;
  assert.strictEqual(r.lyra,7);
  const increased=simulate({solo:solo+1,duo,post,optional,ioniaLevel});
  assert(increased.ender>=r.ender && increased.ionia===r.ionia);
}
assert.strictEqual(cases,13689);
console.log('FIRST WAKE REVIEW ONLY',JSON.stringify({curveBlob,rows,cases,target,boardingFive,low,high}));
