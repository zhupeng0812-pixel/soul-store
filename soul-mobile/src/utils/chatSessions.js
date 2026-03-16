export function appendSessionsByKey(previousSessions = [], nextSessions = []) {
  const seen = new Set();
  const merged = [];

  for (const session of [...previousSessions, ...nextSessions]) {
    if (!session?.session_key || seen.has(session.session_key)) {
      continue;
    }
    seen.add(session.session_key);
    merged.push(session);
  }

  return merged;
}
