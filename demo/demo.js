'use strict';
// No API server or external requests. Only the isolated fictional fixture is available.
function demoTopic(input) {
  const q = input.toLowerCase();
  if (/injur|news|weather|live|schedule|betting|tomorrow/.test(q)) return 'unsupported';
  if (/head[- ]to[- ]head|h2h|meeting|last met|each other|how many times/.test(q)) return 'h2h';
  if (/surfaces|courts|compare.*(hard|clay|grass)/.test(q)) return 'courts';
  if (/last (5|five)/.test(q)) return 'five';
  if (/last|form|recent|record|season|history|streak/.test(q)) return 'form';
  if (/confidence|confident|reliable|sure/.test(q)) return 'confidence';
  if (/data|fictional|source/.test(q)) return 'status';
  if (/model|how.*elo|method|calibrat/.test(q)) return 'method';
  if (/win|favou?r|why|probab|chance|elo|predict|explain|stronger|advantage|odds/.test(q)) return 'prediction';
  return null;
}

window.matchpointDemo = function(path, options) {
  const url = new URL(path, 'https://demo.invalid');
  if (url.pathname === '/api/status') return fixture.status;
  if (url.pathname === '/api/players') {
    const q = (url.searchParams.get('q') || '').toLowerCase();
    return {players: fixture.players.filter(p => p.name.toLowerCase().includes(q))};
  }
  if (url.pathname !== '/api/analyze') throw Error('Unavailable in the offline demo.');
  const {p1, p2, surface, question, history} = JSON.parse(options.body);
  const courts = [...new Set(question.toLowerCase().match(/\b(hard|clay|grass)\b/g) || [])];
  const selected = courts.length === 1 ? courts[0][0].toUpperCase() + courts[0].slice(1) : surface;
  const entry = fixture.cases[[p1, p2, selected].join('/')];
  if (!entry) throw Error('Choose two different demo players.');
  let topic = courts.length > 1 ? 'courts' : demoTopic(question);
  if (!topic && courts.length) {
    topic = history.slice().reverse().map(demoTopic).find(Boolean);
    if (!topic || topic === 'courts' || topic === 'unsupported') topic = 'prediction';
  }
  if (topic === 'h2h' && courts.length) topic = 'surfaceHistory';
  return {...entry, answer: entry.responses[topic || 'unsupported'],
    analysis_mode: 'Fictional season · Surface Elo · Browser only'};
};
