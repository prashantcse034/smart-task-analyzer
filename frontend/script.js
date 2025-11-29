const state = {
  tasks: [],
};

function showMessage(text, type = 'info'){
  const el = document.getElementById('message');
  el.textContent = text;
  el.className = `message ${type}`;
  el.hidden = !text;
}

function parseDeps(str){
  if(!str) return [];
  return String(str)
    .split(',')
    .map(s => s.trim())
    .filter(Boolean);
}

function addTaskFromForm(){
  const title = document.getElementById('title').value.trim() || 'Untitled';
  const due_date = document.getElementById('due_date').value || null;
  const estimated_hours = parseFloat(document.getElementById('estimated_hours').value || '1');
  const importance = parseInt(document.getElementById('importance').value || '5', 10);
  const dependencies = parseDeps(document.getElementById('dependencies').value);

  state.tasks.push({ title, due_date, estimated_hours, importance, dependencies });
  document.getElementById('taskInput').value = JSON.stringify(state.tasks, null, 2);
  showMessage('Task added to JSON input.', 'info');
}

function clearTasks(){
  state.tasks = [];
  document.getElementById('taskInput').value = '';
  showMessage('Tasks cleared.', 'info');
}

function priorityClass(p){
  if(p === 'High') return 'high';
  if(p === 'Medium') return 'medium';
  return 'low';
}

function renderResults(payload){
  const root = document.getElementById('results');
  root.innerHTML = '';

  if(!payload || !payload.results || !Array.isArray(payload.results)){
    root.innerHTML = '<p>No results.</p>';
    return;
  }

  if(payload.cycles && payload.cycles.length){
    const cyc = document.createElement('div');
    cyc.className = 'message error';
    cyc.textContent = `Circular dependencies detected: ${payload.cycles.map(c => c.join(' -> ')).join(' | ')}`;
    root.appendChild(cyc);
  }

  payload.results.forEach(t => {
    const card = document.createElement('div');
    card.className = 'card';

    const badge = document.createElement('span');
    badge.className = `badge ${priorityClass(t.priority)}`;
    badge.textContent = `${t.priority} • ${t.score}`;

    const h3 = document.createElement('h3');
    h3.textContent = t.title || 'Untitled';

    const meta = document.createElement('div');
    meta.className = 'meta';
    meta.innerHTML = `
      <span>Due: ${t.due_date || '—'}</span>
      <span>Effort: ${t.estimated_hours}</span>
      <span>Importance: ${t.importance}</span>
      <span>Depends on: ${(t.dependencies||[]).join(', ') || 'None'}</span>
    `;

    const expl = document.createElement('p');
    expl.textContent = t.explanation || '';

    card.appendChild(badge);
    card.appendChild(h3);
    card.appendChild(meta);
    card.appendChild(expl);
    root.appendChild(card);
  });
}

async function analyze(){
  showMessage('Analyzing...', 'info');
  const analyzeBtn = document.getElementById('analyzeBtn');
  analyzeBtn.disabled = true;
  try{
    const strategy = document.getElementById('strategy').value;
    const input = document.getElementById('taskInput').value.trim();
    let tasks = [];
    if(input){
      tasks = JSON.parse(input);
    }

    const res = await fetch('http://127.0.0.1:8000/api/tasks/analyze/?strategy=' + encodeURIComponent(strategy), {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(tasks)
    });

    if(!res.ok){
      const text = await res.text();
      throw new Error(text || 'Request failed');
    }

    const payload = await res.json();
    renderResults(payload);
    showMessage('Done.', 'info');
  }catch(err){
    console.error(err);
    showMessage('Failed: ' + err.message, 'error');
  }finally{
    analyzeBtn.disabled = false;
  }
}

// Wire events
window.addEventListener('DOMContentLoaded', () => {
  document.getElementById('addTaskBtn').addEventListener('click', addTaskFromForm);
  document.getElementById('clearTasksBtn').addEventListener('click', clearTasks);
  document.getElementById('analyzeBtn').addEventListener('click', analyze);
});
