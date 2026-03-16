import { appendSessionsByKey } from '../utils/chatSessions';

describe('appendSessionsByKey', () => {
  test('keeps the loaded page order and appends older sessions after it', () => {
    const previousSessions = [
      { session_key: 'session-newest', title: 'newest' },
      { session_key: 'session-middle', title: 'middle' },
    ];
    const nextSessions = [
      { session_key: 'session-oldest', title: 'oldest' },
    ];

    expect(appendSessionsByKey(previousSessions, nextSessions)).toEqual([
      { session_key: 'session-newest', title: 'newest' },
      { session_key: 'session-middle', title: 'middle' },
      { session_key: 'session-oldest', title: 'oldest' },
    ]);
  });

  test('deduplicates overlapping pages without replacing the already loaded session', () => {
    const previousSessions = [
      { session_key: 'session-newest', title: 'kept-local-copy' },
    ];
    const nextSessions = [
      { session_key: 'session-newest', title: 'older-page-copy' },
      { session_key: 'session-oldest', title: 'oldest' },
    ];

    expect(appendSessionsByKey(previousSessions, nextSessions)).toEqual([
      { session_key: 'session-newest', title: 'kept-local-copy' },
      { session_key: 'session-oldest', title: 'oldest' },
    ]);
  });
});
