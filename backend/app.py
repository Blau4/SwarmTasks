import os
import socket
from pathlib import Path

import psycopg
from flask import Flask, jsonify, request
from psycopg.rows import dict_row

app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 4096


def connect():
    return psycopg.connect(
        host=os.environ.get('DB_HOST', 'db'),
        dbname=os.environ.get('DB_NAME', 'tasks'),
        user=os.environ.get('DB_USER', 'taskuser'),
        password=Path('/run/secrets/db_password').read_text().strip(),
        connect_timeout=3, row_factory=dict_row,
    )


@app.errorhandler(psycopg.Error)
def database_error(error):
    app.logger.warning('Database operation failed: %s', type(error).__name__)
    return jsonify(error='Az adatbázis átmenetileg nem elérhető.'), 503


@app.get('/api/health')
def health():
    with connect() as conn:
        conn.execute('SELECT id FROM tasks LIMIT 1').fetchone()
    return jsonify(status='ok', instance=socket.gethostname())


@app.get('/api/tasks')
def list_tasks():
    with connect() as conn:
        tasks = conn.execute('SELECT id, title, done FROM tasks ORDER BY id DESC').fetchall()
    return jsonify(tasks=tasks, instance=socket.gethostname())


@app.post('/api/tasks')
def create_task():
    data = request.get_json(silent=True)
    title = data.get('title') if isinstance(data, dict) else None
    if not isinstance(title, str) or not 1 <= len(title.strip()) <= 200:
        return jsonify(error='A feladat neve 1–200 karakter lehet.'), 400
    with connect() as conn:
        task = conn.execute('INSERT INTO tasks (title) VALUES (%s) RETURNING id, title, done', (title.strip(),)).fetchone()
    return jsonify(task), 201


@app.patch('/api/tasks/<int:task_id>')
def update_task(task_id):
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or type(data.get('done')) is not bool:
        return jsonify(error='A done mező logikai érték legyen.'), 400
    with connect() as conn:
        task = conn.execute('UPDATE tasks SET done=%s WHERE id=%s RETURNING id, title, done', (data['done'], task_id)).fetchone()
    return (jsonify(task), 200) if task else (jsonify(error='Nincs ilyen feladat.'), 404)


@app.delete('/api/tasks/<int:task_id>')
def delete_task(task_id):
    with connect() as conn:
        task = conn.execute('DELETE FROM tasks WHERE id=%s RETURNING id', (task_id,)).fetchone()
    return ('', 204) if task else (jsonify(error='Nincs ilyen feladat.'), 404)
