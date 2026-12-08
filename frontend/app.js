const $ = id => document.getElementById(id);
const status = (message, error = false) => {
  $('status').textContent = message;
  $('status').classList.toggle('error', error);
};
async function api(path, method = 'GET', data) {
  const options = {method, cache:'no-store'};
  if (data !== undefined) {options.headers = {'Content-Type':'application/json'}; options.body = JSON.stringify(data);}
  const response = await fetch('/api' + path, options);
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(body.error || `HTTP ${response.status}`);
  }
  return response.status === 204 ? null : response.json();
}
function button(text, cls, action) {
  const element = document.createElement('button'); element.textContent = text; element.className = cls;
  element.addEventListener('click', () => perform(element, action)); return element;
}
async function load() {
  const {tasks, instance} = await api('/tasks');
  $('tasks').replaceChildren(); $('instance').textContent = instance;
  $('count').textContent = `(${tasks.length})`; $('empty').hidden = tasks.length !== 0;
  for (const task of tasks) {
    const li = document.createElement('li'); li.classList.toggle('done', task.done);
    const title = document.createElement('span'); title.textContent = task.title;
    li.append(title, button(task.done ? 'Visszaállítás' : 'Kész', 'secondary', async () => {
      await api(`/tasks/${task.id}`, 'PATCH', {done:!task.done}); status('Feladat módosítva.');
    }), button('Törlés', 'delete', async () => {
      await api(`/tasks/${task.id}`, 'DELETE'); status('Feladat törölve.');
    })); $('tasks').append(li);
  }
}
async function perform(control, action) {
  control.disabled = true;
  try {await action(); await load();} catch (error) {status(error.message, true);} finally {control.disabled = false;}
}
$('task-form').addEventListener('submit', event => {
  event.preventDefault(); const input = $('title');
  perform(event.currentTarget.querySelector('button'), async () => {
    await api('/tasks', 'POST', {title:input.value}); input.value = ''; status('Feladat mentve.');
  });
});
$('refresh').addEventListener('click', () => perform($('refresh'), async () => status('Lista frissítve.')));
load().catch(error => status(error.message, true));
