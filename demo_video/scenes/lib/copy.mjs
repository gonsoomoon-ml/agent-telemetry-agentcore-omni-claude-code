// The operator's working copy (demo_video/tools/operator_pc/run.sh fresh makes it) and its prompts, as the takes of
// Claude Code paste them: the files as they are, without their trailing blank lines.
import fs from 'node:fs';
import path from 'node:path';
import { OUT } from './session.mjs';

export const COPY = path.join(OUT, 'operator-pc', 'home', 'agent-telemetry-agentcore-omni-claude-code');

/** A prompt of the working copy, as the file holds it (its last line end dropped: Enter sends it). */
export const prompt = name => fs.readFileSync(path.join(COPY, 'prompts', name), 'utf8').replace(/\s+$/, '');
