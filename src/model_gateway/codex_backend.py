"""Invoke the installed Codex CLI as a single workbench role."""
from pathlib import Path
import json
import os
import shutil
import subprocess
import tempfile


def run_role(system, conversation, raw, images=()):
    executable = shutil.which('codex')
    if executable is None:
        raise ValueError('CODEX_CLI_NOT_FOUND')
    model = os.environ.get('SHIJIE_CODEX_MODEL')
    prompt = (
        '你是拾阶生成流程中的单个模型角色。只根据下面的对话给出该角色最终产物。'
        '不调用工具，不读取工作目录，不执行或修改文件。历史消息用于延续本角色的修订。'
        + ('最终只输出原始实现源码，不用 Markdown。' if raw else '最终只输出一个 JSON 对象，不用 Markdown。')
        + '\n系统角色：' + system + '\n角色对话（JSON 数据）：'
        + json.dumps(conversation, ensure_ascii=False)
    )
    with tempfile.TemporaryDirectory(prefix='shijie-codex-role-') as directory:
        result_path = Path(directory) / 'response.txt'
        args = [executable, '-a', 'never', 'exec', '-s', 'read-only',
                '--ignore-user-config', '--skip-git-repo-check', '--ephemeral',
                '--disable', 'shell_tool', '--disable', 'shell_snapshot', '--disable', 'plugins',
                '-c', 'analytics.enabled=false',
                # Avoid repeated WebSocket timeouts on networks that only pass HTTPS.
                # A separate ephemeral provider preserves the normal CLI/app settings.
                '-c', 'model_provider="shijie_https"',
                '-c', 'model_providers.shijie_https.name="OpenAI HTTPS"',
                '-c', 'model_providers.shijie_https.requires_openai_auth=true',
                '-c', 'model_providers.shijie_https.supports_websockets=false',
                '--json', '-o', str(result_path)]
        if model:
            args.extend(['-m', model])
        for path in images:
            args.extend(['-i', str(path.resolve())])
        args.append('-')
        try:
            run = subprocess.run(args, input=prompt, cwd=directory, encoding='utf-8',
                                 capture_output=True, errors='replace', timeout=300,
                                 creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        except subprocess.TimeoutExpired as error:
            raise ValueError('CODEX_ROLE_TIMEOUT') from error
        events = []
        for line in run.stdout.splitlines():
            if line.startswith('{'):
                try:
                    events.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
        if run.returncode or not result_path.is_file():
            combined = (run.stdout + run.stderr).lower()
            if 'usage limit' in combined or 'rate limit' in combined:
                raise ValueError('CODEX_USAGE_LIMIT')
            if 'not logged' in combined or 'unauthorized' in combined:
                raise ValueError('CODEX_LOGIN_REQUIRED')
            if 'timed out' in combined:
                raise ValueError('CODEX_SERVICE_TIMEOUT')
            raise ValueError(f'CODEX_ROLE_FAILED_{run.returncode}')
        for event in events:
            item = event.get('item', {})
            if item.get('type') in ('command_execution', 'file_change', 'mcp_tool_call',
                                    'web_search', 'collab_tool_call', 'dynamic_tool_call'):
                raise ValueError('CODEX_ROLE_TOOL_USE')
        usage = next((event.get('usage', {}) for event in reversed(events)
                      if event.get('type') == 'turn.completed'), {})
        thread = next((event.get('thread_id') for event in events
                       if event.get('type') == 'thread.started'), None)
        return (result_path.read_text(encoding='utf-8-sig'),
                {'model': model or 'codex-cli-default', 'usage': usage, 'codex_thread_id': thread,
                 'finish_reason': 'completed', 'transport': 'https'})
