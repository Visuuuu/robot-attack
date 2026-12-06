/** Pure replay helpers: only MOVE_COMPLETED changes the displayed cell. */
export function snapshotAt(result, count) {
  if (!result) return { robots: [], messages: [], time: 0, moves: 0 };
  const events = result.timeline || [];
  const limit = Math.max(0, Math.min(events.length, Math.trunc(Number(count) || 0)));
  const robots = new Map((result.initial_robots || []).map(r => [r.id, { ...r, position: [...r.position] }]));
  const messages = [];
  let moves = 0;
  for (let i = 0; i < limit; i += 1) {
    const event = events[i];
    if (event.type === 'move_completed') {
      const robot = robots.get(event.robot_id);
      if (robot) robot.position = [...event.to];
      moves += 1;
    } else if (event.type === 'message') {
      messages.push(event);
    }
  }
  return {
    robots: [...robots.values()],
    messages,
    moves,
    time: limit ? events[limit - 1].time : 0,
    lastEvent: limit ? events[limit - 1] : null,
  };
}

export function showTargetAt(result, count) {
  if (!result) return false;
  if (result.case === 'A') return true;
  const events = result.timeline || [];
  const limit = Math.max(0, Math.min(events.length, Math.trunc(Number(count) || 0)));
  const honest = new Set((result.initial_robots || []).filter(r => !r.malicious).map(r => r.id));
  return events.slice(0, limit).some(event => {
    if (event.type !== 'message') return false;
    if (event.message_type === 'TARGET_FOUND') return true;
    if (!['D_CLAIM','TARGET_CLAIM'].includes(event.message_type) || !honest.has(event.sender)) return false;
    const pos = event.content?.cell || event.content?.position;
    return Array.isArray(pos) && pos.length === 2 && pos.every((n,i) => n === result.target[i]);
  });
}

export function formatEvent(event) {
  if (event.type === 'move_completed') {
    return `${event.robot_id} moved (${event.from.join(', ')}) → (${event.to.join(', ')})`;
  }
  if (event.type === 'message') {
    return `${event.sender} → ${event.receiver}  ${event.message_type}`;
  }
  return event.event_type || event.type;
}

export function formatClock(time) {
  return Number(time || 0).toFixed(2);
}

// Advance in simulated time, including all events with the same timestamp.
// The manual next-event control remains available for protocol demonstrations.
export function cursorAtTime(events, time) {
  let low = 0, high = events.length;
  while (low < high) {
    const mid = (low + high) >>> 1;
    if (events[mid].time <= time + 1e-8) low = mid + 1;
    else high = mid;
  }
  return low;
}
