'use strict';
// No API server or external requests. Only the isolated fictional fixture is available.
function demoTopic(input) {
  const q = input.toLowerCase();
  if (/injur|news|weather|live|schedule|betting|tomorrow/.test(q)) return 'unsupported';
  if (/head[- ]to[- ]head|h2h|meeting|last met|each other|how many times|played before|met before|faced off|rivalry|last (time|meet|play)|against one another/.test(q)) return 'h2h';
  if (/surfaces|courts|compare.*(hard|clay|grass)/.test(q)) return 'courts';
  if (/last (5|five)/.test(q)) return 'five';
  if (/data|fictional|source/.test(q)) return 'status';
  if (/last|form|recent|record|season|history|streak|momentum|lately/.test(q)) return 'form';
  if (/confidence|confident|reliable|sure/.test(q)) return 'confidence';
  if (/model|how.*elo|method|calibrat/.test(q)) return 'method';
  if (/win|favou?r|why|probab|chance|elo|predict|explain|stronger|advantage|odds|upper hand|toss[- ]?up/.test(q)) return 'prediction';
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
  const other = selected === 'Clay' ? 'grass' : 'clay';
  const followups = {
    h2h: 'What about ' + other + '?',
    surfaceHistory: 'Who is favored on ' + selected.toLowerCase() + '?',
    prediction: 'Does the favorite change across surfaces?',
    courts: 'How did they do in their last five matches?',
    form: 'How did they do in their last five matches?',
    five: 'Have they played before?',
    confidence: 'How does surface Elo work?',
  };
  return {...entry, answer: entry.responses[topic || 'unsupported'],
    followup: followups[topic] || 'Who is favored and why?',
    analysis_mode: 'Fictional season · Surface Elo · Browser only'};
};
