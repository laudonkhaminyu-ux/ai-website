#!/usr/bin/env python3
"""
Simple AI Website Server

This server provides a lightweight web UI and chat API for an AI assistant.
It uses only Python stdlib and runs entirely locally. The AI response engine
is built in, so no external OpenAI connection is required.
"""

import json
import re
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
PORT = int(os.environ.get('AI_WEBSERVER_PORT', '8765'))
SYSTEM_PROMPT = os.environ.get(
    'AI_SYSTEM_PROMPT',
    'You are a powerful, helpful AI assistant that answers clearly and fully.'
)

HTML_PAGE_TEMPLATE = '''<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>AI Web Assistant</title>
  <style>
    body { margin:0; font-family: Inter, system-ui, sans-serif; background:#0f172a; color:#e2e8f0; }
    .page { max-width:960px; margin:0 auto; padding:24px; }
    .header { display:flex; align-items:center; justify-content:space-between; gap:16px; flex-wrap:wrap; }
    .title { font-size:clamp(2rem,4vw,3rem); margin:0; }
    .subtitle { color:#94a3b8; margin:0; max-width:720px; }
    .chat { margin-top:24px; border-radius:24px; padding:20px; background:#111827; box-shadow:0 20px 60px rgba(15,23,42,.4); }
    .messages { display:grid; gap:16px; }
    .bubble { padding:18px 20px; border-radius:20px; line-height:1.6; max-width:88%; }
    .bubble.user { background:#1d4ed8; color:#fff; justify-self:end; }
    .bubble.assistant { background:#334155; color:#e2e8f0; justify-self:start; }
    .form { margin-top:20px; display:grid; gap:12px; }
    textarea { width:100%; min-height:120px; border:none; border-radius:16px; padding:16px; resize:vertical; background:#0f172a; color:#e2e8f0; border:1px solid #334155; }
    button { border:none; border-radius:14px; padding:14px 20px; background:#2563eb; color:#fff; font-weight:700; cursor:pointer; transition:.2s ease; }
    button:hover { background:#1d4ed8; }
    .note { color:#94a3b8; font-size:.95rem; }
    .status { margin-top:8px; color:#60a5fa; }
  </style>
</head>
<body>
  <div class="page">
    <div class="header">
      <div>
        <h1 class="title">AI Web Assistant</h1>
        <p class="subtitle">Ask anything, build ideas, write code, or get research help instantly. The AI response is generated locally by this website.</p>
      </div>
      <div class="note">Server port: {port}</div>
    </div>

    <div class="chat">
      <div class="messages" id="messages"></div>
      <div class="form">
        <textarea id="prompt" placeholder="Type your question here..."></textarea>
        <button id="send">Send to AI</button>
        <div class="status" id="status"></div>
      </div>
    </div>
  </div>

  <script>
    const messagesEl = document.getElementById('messages');
    const promptEl = document.getElementById('prompt');
    const statusEl = document.getElementById('status');
    const sendBtn = document.getElementById('send');
    let history = [];

    function addMessage(role, text) {
      const bubble = document.createElement('div');
      bubble.className = 'bubble ' + role;
      bubble.textContent = text;
      messagesEl.appendChild(bubble);
      messagesEl.scrollTop = messagesEl.scrollHeight;
    }

    async function sendMessage() {
      const prompt = promptEl.value.trim();
      if (!prompt) return;
      addMessage('user', prompt);
      history.push({ role: 'user', content: prompt });
      promptEl.value = '';
      statusEl.textContent = 'Thinking...';
      sendBtn.disabled = true;

      try {
        const resp = await fetch('/api/chat', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ message: prompt, history })
        });

        if (!resp.ok) {
          throw new Error('Server returned ' + resp.status);
        }

        const data = await resp.json();
        const answer = data.answer || 'No answer received.';
        addMessage('assistant', answer);
        history.push({ role: 'assistant', content: answer });
        statusEl.textContent = data.info || 'Response received.';
      } catch (error) {
        const message = 'Request failed: ' + error.message;
        addMessage('assistant', message);
        statusEl.textContent = 'Error';
      } finally {
        sendBtn.disabled = false;
      }
    }

    sendBtn.addEventListener('click', sendMessage);
    promptEl.addEventListener('keydown', event => {
      if (event.key === 'Enter' && !event.shiftKey) {
        event.preventDefault();
        sendMessage();
      }
    });

    addMessage('assistant', 'Hello! I am your AI assistant. Ask me anything.');
  </script>
</body>
</html>
'''

HTML_PAGE = HTML_PAGE_TEMPLATE.replace('{port}', str(PORT))


class AIHandler(BaseHTTPRequestHandler):
    def _set_headers(self, status=200, content_type='application/json; charset=utf-8'):
        self.send_response(status)
        self.send_header('Content-Type', content_type)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()

    def do_GET(self):
        if self.path in ('/', '/index.html'):
            self._set_headers(200, 'text/html; charset=utf-8')
            self.wfile.write(HTML_PAGE.encode('utf-8'))
            return

        self._set_headers(404)
        self.wfile.write(json.dumps({'error': 'Not found'}).encode('utf-8'))

    def do_POST(self):
        if self.path != '/api/chat':
            self._set_headers(404)
            self.wfile.write(json.dumps({'error': 'Not found'}).encode('utf-8'))
            return

        length = int(self.headers.get('Content-Length', 0))
        raw_body = self.rfile.read(length).decode('utf-8')
        try:
            data = json.loads(raw_body)
        except json.JSONDecodeError:
            self._set_headers(400)
            self.wfile.write(json.dumps({'error': 'Invalid JSON'}).encode('utf-8'))
            return

        message = data.get('message', '')
        history = data.get('history', [])
        if not isinstance(message, str) or not message.strip():
            self._set_headers(400)
            self.wfile.write(json.dumps({'error': 'Message is required.'}).encode('utf-8'))
            return

        answer, info = get_ai_answer(message.strip(), history)
        self._set_headers(200)
        self.wfile.write(json.dumps({'answer': answer, 'info': info}, ensure_ascii=False).encode('utf-8'))


def get_ai_answer(message, history):
    try:
        return local_ai_answer(message, history), 'Powered by local AI engine.'
    except Exception as exc:
        return ('Sorry, the local assistant encountered an internal error.', f'Error: {exc}')


def local_ai_answer(message, history):
    text = message.strip()
    if not text:
        return 'Please type a question or request so I can help.'

    low = text.lower()
    context = summarize_history(history)

    response = get_direct_response(low, text)
    if response is not None:
        return response

    math_answer = try_compute_math(low)
    if math_answer is not None:
        return math_answer

    if matches_any(low, ('python', 'code', 'script', 'function', 'class')):
        return build_code_response(text)

    if matches_any(low, ('website', 'web', 'html', 'css', 'javascript')):
        return build_web_response()

    if matches_any(low, ('explain', 'describe', 'what is', 'why', 'how')):
        return build_explanation_response(text)

    if matches_any(low, ('summarize', 'short', 'brief', 'tl;dr')):
        return build_summary_response()

    return build_general_response(context)


def get_direct_response(low, text):
    if starts_with_any(low, ('hi', 'hello', 'hey', 'good morning', 'good afternoon', 'good evening')):
        return 'Hello! I am your local AI assistant. Ask me for code help, explanations, summaries, or anything you want to build.'

    if 'thank' in low:
        return 'You are welcome! If you want more help, just ask another question.'

    if 'your name' in low or 'who are you' in low:
        return 'I am a local AI assistant built into this website. I generate answers directly without any external API.'

    if matches_any(low, ('debug', 'error', 'bug', 'issue', 'fix')):
        return build_debug_response(text)

    if matches_any(low, ('plan', 'architecture', 'project', 'roadmap')):
        return build_plan_response()

    if matches_any(low, ('performance', 'optimize', 'scale', 'speed')):
        return build_performance_response()

    return None


def matches_any(text, keywords):
    return any(keyword in text for keyword in keywords)


def starts_with_any(text, prefixes):
    return any(text.startswith(prefix) for prefix in prefixes)


def summarize_history(history):
    if not isinstance(history, list) or not history:
        return ''
    previous = [item.get('content', '').strip() for item in history if isinstance(item, dict) and item.get('content')]
    if not previous:
        return ''
    return f'Previously we discussed: {previous[-1]}. '


def try_compute_math(text):
    expression = re.search(r'(-?\d+(?:\.\d+)?)\s*([+\-*/x×])\s*(-?\d+(?:\.\d+)?)', text)
    if not expression:
        return None

    left = float(expression.group(1))
    operator = expression.group(2)
    right = float(expression.group(3))

    if operator in ('x', '×'):
        result = left * right
    elif operator == '+':
        result = left + right
    elif operator == '-':
        result = left - right
    else:
        if right == 0:
            return 'Division by zero is not allowed.'
        result = left / right

    if result.is_integer():
        result = int(result)
    return f'The result is {result}.'


def build_code_response(text):
    low = text.lower()
    if 'python' in low:
        return (
            'Here is a simple Python starter example:\n\n'
            'def greet(name):\n'
            '    return f"Hello, {name}!"\n\n'
            'print(greet("world"))\n\n'
            'Tell me what you want to build, and I will refine this into a complete snippet.'
        )
    if 'flask' in low or 'api' in low or 'endpoint' in low:
        return (
            'Use Flask for a simple local API:\n\n'
            'from flask import Flask, request, jsonify\n\n'
            'app = Flask(__name__)\n\n'
            '@app.route("/api/chat", methods=["POST"])\n'
            'def chat():\n'
            '    data = request.get_json()\n'
            '    return jsonify({"response": "Hello from Flask!"})\n\n'
            'if __name__ == "__main__":\n'
            '    app.run(debug=True)\n\n'
            'Share your desired API behavior and I can customize this further.'
        )
    if 'html' in low or 'css' in low or 'javascript' in low:
        return (
            'Here is a minimal web page template you can use:\n\n'
            '<!doctype html>\n'
            '<html lang="en">\n'
            '<head>\n'
            '  <meta charset="utf-8">\n'
            '  <title>My Web Page</title>\n'
            '  <style>body { font-family: system-ui; padding: 20px; }</style>\n'
            '</head>\n'
            '<body>\n'
            '  <h1>Hello, world!</h1>\n'
            '  <p>This is a local website example.</p>\n'
            '</body>\n'
            '</html>\n\n'
            'Describe the type of website or interaction you want, and I will extend it.'
        )
    return (
        'I can help with code and scripts in Python, JavaScript, HTML/CSS, and more. '
        'Tell me the language and what you want to do, and I will provide a working example.'
    )


def build_debug_response(text):
    if 'traceback' in text.lower() or 'exception' in text.lower():
        return (
            'Start by reading the traceback from top to bottom. Identify the first line in your own code and inspect the variables there. '
            'If you paste the error output and the relevant code, I can help pinpoint the exact fix.'
        )
    if 'none' in text.lower() or 'null' in text.lower() or 'undefined' in text.lower():
        return (
            'A None/null error usually means a value was not initialized before use. Check where that variable is assigned and add guard checks before using it.'
        )
    return (
        'When debugging, isolate the smallest failing case, reproduce it reliably, and inspect the value of each variable step by step. '
        'Share the error message and the relevant code, and I will help you resolve it.'
    )


def build_plan_response():
    return (
        'A strong project plan starts with the user goal, the main features, and the data flow. '
        'Break the work into smaller tasks such as UX, data handling, backend logic, and deployment. '
        'Tell me your project goals and I will give you a clear implementation roadmap.'
    )


def build_performance_response():
    return (
        'To improve performance, identify the bottleneck first using timing or profiling. '
        'Then optimize the most expensive operations, reduce repeated work, cache results, and avoid unnecessary allocations. '
        'If you share the slow code or workload, I can suggest concrete improvements.'
    )


def build_explanation_response(text):
    if 'function' in text.lower() and 'python' in text.lower():
        return 'A function is a reusable block of code that performs a task. In Python, you define it with def and call it by name with arguments.'
    if 'api' in text.lower():
        return 'An API is a set of rules and endpoints that let software programs communicate. It often uses HTTP requests and JSON data.'
    return 'I understand your question and can explain it clearly. Please provide a bit more detail if you want a deeper answer.'


def build_summary_response():
    return 'You asked for a summary. In short: provide a clear question, and I can explain it step by step or give you a code example.'


def build_web_response():
    return (
        'To build a website, start with HTML for structure, CSS for styling, and JavaScript for interactivity. '
        'If you want, I can generate a complete example for your goal.'
    )


def build_general_response(context):
    base = (
        'I can help with explanations, code, web development, and practical guidance. '
        'Please tell me what you want to do, and I will give you a full answer.'
    )
    return f'{base} {context}' if context else base


def run_server():
    server = HTTPServer(('0.0.0.0', PORT), AIHandler)
    print(f'AI Website running on http://localhost:{PORT}')
    print('Local AI engine is active. No external API connection is required.')
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print('\nShutting down')
        server.server_close()


if __name__ == '__main__':
    run_server()
