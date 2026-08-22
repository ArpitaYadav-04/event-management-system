const http = require('http');
const fs = require('fs');
const path = require('path');
const { URL } = require('url');

const PORT = process.env.PORT || 3000;
const ROOT = __dirname;
const DATA_FILE = path.join(ROOT, 'data.json');
const MIME_TYPES = { '.html': 'text/html', '.css': 'text/css', '.js': 'text/javascript', '.json': 'application/json', '.ico': 'image/x-icon' };

function readData() {
  return JSON.parse(fs.readFileSync(DATA_FILE, 'utf8'));
}

function writeData(data) {
  fs.writeFileSync(DATA_FILE, JSON.stringify(data, null, 2) + '\n');
}

function sendJson(response, status, payload) {
  response.writeHead(status, { 'Content-Type': 'application/json', 'Access-Control-Allow-Origin': '*' });
  response.end(JSON.stringify(payload));
}

function readBody(request) {
  return new Promise((resolve, reject) => {
    let body = '';
    request.on('data', chunk => { body += chunk; });
    request.on('end', () => {
      try { resolve(body ? JSON.parse(body) : {}); } catch (error) { reject(error); }
    });
    request.on('error', reject);
  });
}

const server = http.createServer(async (request, response) => {
  const url = new URL(request.url, `http://${request.headers.host}`);
  if (request.method === 'OPTIONS') {
    response.writeHead(204, { 'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Methods': 'GET,POST,PATCH,OPTIONS', 'Access-Control-Allow-Headers': 'Content-Type' });
    return response.end();
  }

  try {
    const data = readData();
    if (url.pathname === '/api/health') return sendJson(response, 200, { ok: true, service: 'gatherly-api' });
    if (url.pathname === '/api/events' && request.method === 'GET') return sendJson(response, 200, data.events);
    if (url.pathname === '/api/guests' && request.method === 'GET') return sendJson(response, 200, data.guests);
    if (url.pathname === '/api/tasks' && request.method === 'GET') return sendJson(response, 200, data.tasks);
    if (url.pathname === '/api/events' && request.method === 'POST') {
      const input = await readBody(request);
      if (!input.name || !input.date || !input.location) return sendJson(response, 400, { error: 'name, date, and location are required' });
      const event = { id: Date.now(), name: input.name, type: input.type || 'Community', date: input.date, location: input.location, registered: 0, capacity: 100 };
      data.events.push(event);
      writeData(data);
      return sendJson(response, 201, event);
    }
    const taskMatch = url.pathname.match(/^\/api\/tasks\/(\d+)$/);
    if (taskMatch && request.method === 'PATCH') {
      const input = await readBody(request);
      const task = data.tasks.find(item => item.id === Number(taskMatch[1]));
      if (!task) return sendJson(response, 404, { error: 'Task not found' });
      task.completed = Boolean(input.completed);
      writeData(data);
      return sendJson(response, 200, task);
    }

    const requested = url.pathname === '/' ? '/INDEX.HTML' : url.pathname;
    const filePath = path.normalize(path.join(ROOT, requested));
    if (!filePath.startsWith(ROOT)) return sendJson(response, 403, { error: 'Forbidden' });
    const extension = path.extname(filePath).toLowerCase();
    if (!MIME_TYPES[extension]) return sendJson(response, 404, { error: 'Not found' });
    fs.readFile(filePath, (error, content) => {
      if (error) return sendJson(response, 404, { error: 'Not found' });
      response.writeHead(200, { 'Content-Type': MIME_TYPES[extension] });
      response.end(content);
    });
  } catch (error) {
    sendJson(response, 500, { error: 'Internal server error' });
  }
});

server.listen(PORT, () => console.log(`Gatherly running at http://localhost:${PORT}`));
