import test from 'node:test';
import assert from 'node:assert/strict';
import { snapshotAt, showTargetAt, formatEvent, formatClock, cursorAtTime } from '../src/replay.js';

const sample = {
  case: 'B',
  initial_robots: [
    { id: 'R1', position: [1, 1], status: 'SEARCHING', malicious: false },
    { id: 'R2', position: [3, 3], status: 'SEARCHING', malicious: false },
  ],
  timeline: [
    { index: 1, time: .01, type: 'message', sender: 'R1', receiver: 'R2', message_type: 'CELL_REQUEST' },
    { index: 2, time: 1.00, type: 'move_completed', robot_id: 'R1', from: [1, 1], to: [1, 2] },
    { index: 3, time: 1.01, type: 'message', sender: 'R1', receiver: 'R2', message_type: 'TARGET_FOUND' },
  ],
};

test('initial state uses actual registered robot positions', () => {
  const state = snapshotAt(sample, 0);
  assert.deepEqual(state.robots.map(r => r.position), [[1, 1], [3, 3]]);
  assert.equal(state.time, 0);
});
test('message alone never changes a robot position', () => {
  assert.deepEqual(snapshotAt(sample, 1).robots[0].position, [1, 1]);
});
test('completed movement changes exactly the relevant robot', () => {
  const state = snapshotAt(sample, 2);
  assert.deepEqual(state.robots.map(r => r.position), [[1, 2], [3, 3]]);
  assert.equal(state.moves, 1);
  assert.equal(state.messages.length, 1);
});
test('target remains hidden until TARGET_FOUND delivery for unknown-target cases', () => {
  assert.equal(showTargetAt(sample, 2), false);
  assert.equal(showTargetAt(sample, 3), true);
});
test('Case A displays its initially known target', () => {
  assert.equal(showTargetAt({ ...sample, case: 'A' }, 0), true);
});
test('event index is clamped and positions do not mutate input', () => {
  snapshotAt(sample, 100);
  assert.deepEqual(sample.initial_robots[0].position, [1, 1]);
  assert.deepEqual(snapshotAt(sample, -5).robots[0].position, [1, 1]);
});
test('formatting shows actual message metadata and clock precision', () => {
  assert.match(formatEvent(sample.timeline[0]), /CELL_REQUEST/);
  assert.equal(formatClock(1.234), '1.23');
});

test('integrated Case D does not reveal the target on a Byzantine claim', () => {
  const result = { case: 'D2', target: [4,4], initial_robots: [
    {id:'R1', malicious:false}, {id:'R5', malicious:true}], timeline: [
    {type:'message', sender:'R5', message_type:'D_CLAIM', content:{cell:[4,4]}},
    {type:'message', sender:'R1', message_type:'D_CLAIM', content:{cell:[4,4]}},
  ]};
  assert.equal(showTargetAt(result,1),false);
  assert.equal(showTargetAt(result,2),true);
});

test('time playback batches communication and simultaneous events without skipping moves', () => {
  const events = [...sample.timeline, { index: 4, time: 1.01, type: 'message' }];
  assert.equal(cursorAtTime(events, 0), 0);
  assert.equal(cursorAtTime(events, 0.5), 1);
  assert.equal(cursorAtTime(events, 1), 2);
  assert.equal(cursorAtTime(events, 1.01), 4);
  assert.equal(cursorAtTime(events, 100), 4);
});
