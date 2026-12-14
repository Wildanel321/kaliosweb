<script lang="ts">
	import { onDestroy, onMount, tick } from 'svelte';
	import { goto } from '$app/navigation';
	import { Terminal } from '@xterm/xterm';
	import { FitAddon } from '@xterm/addon-fit';
	import '@xterm/xterm/css/xterm.css';
	import AppShell from '$lib/components/AppShell.svelte';
	import StatePanel from '$lib/components/StatePanel.svelte';
	import { apiFetch, buildWsUrl } from '$lib/api';
	import { authState } from '$lib/stores/auth.svelte';

	interface TermSession {
		id: string;
		title: string;
		pid: number;
		cols: number;
		rows: number;
		created_at: string;
	}

	let loading = $state(true);
	let error = $state('');
	let actionError = $state('');
	let sessions = $state<TermSession[]>([]);
	let maxSessions = $state(2);
	let activeId = $state<string | null>(null);
	let creating = $state(false);
	let terminalHost = $state<HTMLDivElement | null>(null);

	let term: Terminal | null = null;
	let fitAddon: FitAddon | null = null;
	let ws: WebSocket | null = null;
	let resizeObserver: ResizeObserver | null = null;

	function teardownSocketAndTerm() {
		if (resizeObserver) {
			resizeObserver.disconnect();
			resizeObserver = null;
		}
		if (ws) {
			ws.close();
			ws = null;
		}
		if (term) {
			term.dispose();
			term = null;
		}
		fitAddon = null;
	}

	async function attachTerminal(sessionId: string) {
		teardownSocketAndTerm();
		activeId = sessionId;
		await tick();
		if (!terminalHost) return;

		const instance = new Terminal({
			cursorBlink: true,
			fontSize: 13,
			fontFamily: '"JetBrains Mono", ui-monospace, SFMono-Regular, Menlo, monospace',
			theme: {
				background: '#0B0F14',
				foreground: '#E6EDF3',
				cursor: '#22D3EE',
				selectionBackground: '#22D3EE44'
			}
		});
		const fitter = new FitAddon();
		instance.loadAddon(fitter);
		instance.open(terminalHost);
		fitter.fit();
		instance.focus();

		term = instance;
		fitAddon = fitter;

		const socket = new WebSocket(buildWsUrl(`/ws/terminal/${sessionId}`));
		ws = socket;

		socket.onopen = () => {
			if (fitAddon && term) {
				fitAddon.fit();
				socket.send(JSON.stringify({ type: 'resize', cols: term.cols, rows: term.rows }));
			}
		};

		socket.onmessage = (event) => {
			try {
				const msg = JSON.parse(event.data);
				if (msg.type === 'output' && typeof msg.data === 'string') {
					instance.write(msg.data);
				} else if (msg.type === 'exit') {
					instance.writeln(`\r\n[Session ended: ${msg.reason ?? 'closed'}]`);
				}
			} catch {
				// Ignore malformed frames
			}
		};

		socket.onerror = () => {
			actionError = 'Terminal WebSocket connection interrupted.';
		};

		instance.onData((data) => {
			if (socket.readyState === WebSocket.OPEN) {
				socket.send(JSON.stringify({ type: 'input', data }));
			}
		});

		resizeObserver = new ResizeObserver(() => {
			if (!fitAddon || !term || socket.readyState !== WebSocket.OPEN) return;
			fitAddon.fit();
			socket.send(JSON.stringify({ type: 'resize', cols: term.cols, rows: term.rows }));
		});
		resizeObserver.observe(terminalHost);
	}

	async function loadSessions() {
		loading = true;
		error = '';
		try {
			const res = await apiFetch<{ items: TermSession[]; max_sessions: number }>('/terminal/sessions');
			sessions = res.items;
			maxSessions = res.max_sessions;
			if (sessions.length > 0 && (!activeId || !sessions.some((s) => s.id === activeId))) {
				await attachTerminal(sessions[0].id);
			} else if (sessions.length === 0) {
				teardownSocketAndTerm();
				activeId = null;
			}
		} catch (err) {
			error = err instanceof Error ? err.message : 'Unable to load terminal sessions.';
		} finally {
			loading = false;
		}
	}

	async function openNewSession() {
		actionError = '';
		creating = true;
		try {
			const res = await apiFetch<{ session: TermSession }>('/terminal/sessions', {
				method: 'POST',
				body: JSON.stringify({
					cols: term?.cols ?? 100,
					rows: term?.rows ?? 30
				})
			});
			sessions = [...sessions, res.session];
			await attachTerminal(res.session.id);
		} catch (err) {
			actionError = err instanceof Error ? err.message : 'Unable to create PTY terminal session.';
		} finally {
			creating = false;
		}
	}

	async function closeSession(id: string) {
		actionError = '';
		try {
			await apiFetch(`/terminal/sessions/${id}`, { method: 'DELETE' });
			sessions = sessions.filter((s) => s.id !== id);
			if (activeId === id) {
				if (sessions.length > 0) {
					await attachTerminal(sessions[0].id);
				} else {
					teardownSocketAndTerm();
					activeId = null;
				}
			}
		} catch (err) {
			actionError = err instanceof Error ? err.message : 'Unable to close terminal session.';
		}
	}

	onMount(async () => {
		const status = await authState.refresh();
		if (!status?.authenticated) {
			goto('/login');
			return;
		}
		await loadSessions();
	});

	onDestroy(() => {
		teardownSocketAndTerm();
	});
</script>

<AppShell
	title="Web Terminal"
	subtitle="Native Kali Linux PTY shell sessions via WebSocket and xterm.js."
>
	{#if authState.user?.role === 'viewer'}
		<StatePanel
			kind="error"
			title="Terminal access restricted"
			message="Viewer accounts are read-only. Sign in as an operator or administrator to open shell sessions."
		/>
	{:else if loading}
		<StatePanel kind="loading" title="Checking terminal sessions" message="Inspecting active PTY slots..." />
	{:else if error}
		<StatePanel kind="error" title="Terminal subsystem unavailable" message={error} actionLabel="Retry" onAction={loadSessions} />
	{:else}
		<div class="flex flex-wrap items-center justify-between gap-3 rounded-md border border-[#263244] bg-[#121821] px-4 py-3">
			<div class="flex flex-wrap items-center gap-2" role="tablist" aria-label="Terminal sessions">
				{#each sessions as sess}
					<div class="inline-flex items-center rounded border {activeId === sess.id
						? 'border-[#22D3EE] bg-[#192230]'
						: 'border-[#263244] bg-[#0B0F14]'}">
						<button
							type="button"
							role="tab"
							aria-selected={activeId === sess.id}
							onclick={() => attachTerminal(sess.id)}
							class="min-h-11 px-3 py-1.5 font-mono text-xs text-[#E6EDF3]"
						>
							{sess.title} (PID {sess.pid})
						</button>
						<button
							type="button"
							aria-label={`Close ${sess.title}`}
							onclick={() => closeSession(sess.id)}
							class="min-h-11 px-2.5 text-xs text-[#9FB0C3] hover:text-[#EF4444]"
						>
							x
						</button>
					</div>
				{/each}
			</div>

			<div class="flex items-center gap-3">
				<span class="font-mono text-xs text-[#9FB0C3]">
					{sessions.length} / {maxSessions} active
				</span>
				<button
					type="button"
					disabled={creating || sessions.length >= maxSessions}
					onclick={openNewSession}
					class="min-h-11 rounded bg-[#22D3EE] px-4 py-2 text-sm font-semibold text-[#0B0F14] hover:bg-[#22D3EE]/90 disabled:opacity-40"
				>
					{creating ? 'Opening...' : 'New Terminal'}
				</button>
			</div>
		</div>

		{#if actionError}
			<div role="alert" class="rounded border border-[#EF4444]/50 bg-[#EF4444]/10 px-4 py-3 text-sm text-[#FCA5A5]">
				{actionError}
			</div>
		{/if}

		{#if sessions.length === 0}
			<StatePanel
				kind="empty"
				title="No active terminal sessions"
				message="Open a native Kali shell session (up to configured limit to preserve RAM)."
				actionLabel="Launch Shell"
				onAction={openNewSession}
			/>
		{:else}
			<div class="rounded-md border border-[#263244] bg-[#0B0F14] p-2">
				<div bind:this={terminalHost} class="h-[62vh] min-h-[360px] w-full"></div>
			</div>
		{/if}
	{/if}
</AppShell>
