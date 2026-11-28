"""Run the complete official harness, preserving failure and annotating safe summaries.

No raw log file is created. Output is sanitized before printing. This does
not select, suppress, retry or skip any upstream test target.
"""
import os
import re
import subprocess
import sys
import urllib.parse

LIMIT = 4096


def safe(text):
    if len(text.encode('utf-8')) > LIMIT:
        return '[harness line omitted: over limit]'
    if '\x1b' in text or '\x9b' in text:
        return '[harness line omitted: terminal control]'
    for key in ('GH_TOKEN', 'GITHUB_TOKEN'):
        secret = os.environ.get(key)
        if secret:
            text = text.replace(secret, '[REDACTED]')
    text = re.sub(r'(?i)\b(?:proxy-)?authorization\s*[:=].*', 'Authorization: [REDACTED]', text)
    text = re.sub(r'(?i)\b(?:bearer|basic)\s+\S+', '[REDACTED AUTH]', text)
    text = re.sub(r'\b(?:gh[pousr]_[A-Za-z0-9_]+|github_pat_[A-Za-z0-9_]+)\b', '[REDACTED TOKEN]', text)
    text = re.sub(r'''(?i)((?:access_token|refresh_token|client_secret|password|api_key|token)["']?\s*[:=]\s*)(?:"[^"\n]*"|'[^'\n]*'|\S+)''', r'\1[REDACTED]', text)
    def url(match):
        try:
            parsed = urllib.parse.urlsplit(match.group())
            host = parsed.hostname or ''
            if parsed.port:
                host += ':' + str(parsed.port)
            return urllib.parse.urlunsplit((parsed.scheme, host, parsed.path,
                'REDACTED' if parsed.query else '', 'REDACTED' if parsed.fragment else ''))
        except ValueError:
            return '[REDACTED URL]'
    return re.sub(r'''https?://[^\s<>"']+''', url, text)


def escape(text):
    return text.replace('%', '%25').replace('\r', '%0D').replace('\n', '%0A')


def run(argv):
    failures = []
    process = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    assert process.stdout is not None
    # Bounded readline: discard an oversized logical line rather than retain
    # a partial credential or allocate an unbounded diagnostic string.
    while True:
        raw = process.stdout.readline(LIMIT + 1)
        if not raw:
            break
        if len(raw) > LIMIT:
            while raw and not raw.endswith(b'\n'):
                raw = process.stdout.readline(LIMIT + 1)
            print('[harness line omitted: over limit]', flush=True)
            continue
        line = safe(raw.decode('utf-8', errors='replace').rstrip('\r\n'))
        # Escape workflow-command syntax controlled by test output.
        print('harness | ' + line, flush=True)
        if re.search(r'(?i)(error:|failed|failure|expectation failed|XCTAssert)', line):
            if len(failures) < 20:
                failures.append(line)
    process.stdout.close()
    code = process.wait()
    if code:
        for line in failures:
            print('::error title=Harness failure evidence::' + escape(line), flush=True)
        if not failures:
            print('::error title=Harness failed::No bounded test assertion was captured; inspect this step output.', flush=True)
    return code if code >= 0 else 128 - code


def main():
    scratch = os.environ['RUNNER_TEMP'].rstrip('/') + '/diagnostic-spm-' + os.environ['GITHUB_RUN_ID'] + '-' + os.environ['GITHUB_RUN_ATTEMPT']
    return run(['make', 'harness', 'SWIFTPM_SCRATCH=' + scratch])


if __name__ == '__main__':
    sys.exit(main())
