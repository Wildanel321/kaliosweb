<script lang="ts">
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import AppShell from '$lib/components/AppShell.svelte';
	import StatePanel from '$lib/components/StatePanel.svelte';
	import { apiFetch } from '$lib/api';
	import { formatBytes } from '$lib/format';
	import { authState } from '$lib/stores/auth.svelte';

	interface ProcessRow {
		pid: number;
		name: string;
		username: string;
		status: string;
		cpu_percent: number;
		memory_percent: number;
		rss_bytes: number;
		cmdline: string;
	}

	let loading = $state(true);
	let error = $state('');
	let feedback = $state('');
	let search = $state('');
	let sortBy = $state<'cpu' | 'memory' | 'pid'>('cpu');
	let totalProcesses = $state(0);
	let items = $state<ProcessRow[]>([]);

	const canSignal = $derived(authState.user?.role === 'admin' || authState.user?.role === 'operator');

	async function loadProcesses() {
		loading = true;
		error = '';
		try {
			const params = new URLSearchParams({ sort_by: sortBy, limit: '150' });
			if (search.trim()) params.set('search', search.trim());
			const res = await apiFetch<{ total_processes: number; items: ProcessRow[] }>(`/processes?${params}`);
			totalProcesses = res.total_processes;
			items = res.items;
		} catch (err) {
			error = err instanceof Error ? err.message : 'Unable to enumerate host processes.';
		} finally {
			loading = false;
		}
	}

	async function sendSignal(pid: number, signal: 'TERM' | 'KILL') {
		feedback = '';
		try {
			const res = await apiFetch<{ pid: number; name: string; signal: string }>(`/processes/${pid}/signal`, {
				method: 'POST',
				body: JSON.stringify({ signal })
			});
			feedback = `Sent SIG${res.signal} to ${res.name} (PID ${res.pid}).`;
			await loadProcesses();
		} catch (err) {
			feedback = err instanceof Error ? err.message : 'Signal failed.';
		}
	}

	onMount(async () => {
		const status = await authState.refresh();
		if (!status?.authenticated) {
			goto('/login');
			return;
		}
		await loadProcesses();
	});
</script>

<AppShell title="Process Manager" subtitle="Inspect running Linux processes and send controlled signals.">
	<form
		onsubmit={(e) => {
			e.preventDefault();
			loadProcesses();
		}}
		class="grid gap-3 rounded-md border border-[#263244] bg-[#121821] p-4 sm:grid-cols-3"
	>
		<div>
			<label for="proc-search" class="block text-xs font-medium text-[#9FB0C3] mb-1">Filter by name, PID, or user</label>
			<input
				id="proc-search"
				type="text"
				bind:value={search}
				placeholder="python, sshd, 1024..."
				class="w-full min-h-11 rounded border border-[#263244] bg-[#0B0F14] px-3 py-2 text-sm text-[#E6EDF3]"
			/>
		</div>
		<div>
			<label for="proc-sort" class="block text-xs font-medium text-[#9FB0C3] mb-1">Sort By</label>
			<select
				id="proc-sort"
				bind:value={sortBy}
				class="w-full min-h-11 rounded border border-[#263244] bg-[#0B0F14] px-3 py-2 text-sm text-[#E6EDF3]"
			>
				<option value="cpu">CPU %</option>
				<option value="memory">Memory RSS</option>
				<option value="pid">PID</option>
			</select>
		</div>
		<div class="flex items-end">
			<button
				type="submit"
				class="w-full min-h-11 rounded bg-[#22D3EE] px-4 py-2 text-sm font-semibold text-[#0B0F14] hover:bg-[#22D3EE]/90"
			>
				Refresh Processes
			</button>
		</div>
	</form>

	{#if feedback}
		<div role="status" class="rounded border border-[#22D3EE]/40 bg-[#121821] px-4 py-3 text-sm text-[#E6EDF3]">
			{feedback}
		</div>
	{/if}

	{#if loading}
		<StatePanel kind="loading" title="Reading process table" message="Sampling psutil process metrics..." />
	{:else if error}
		<StatePanel kind="error" title="Process list failed" message={error} actionLabel="Retry" onAction={loadProcesses} />
	{:else if items.length === 0}
		<StatePanel kind="empty" title="No matching processes" message="No active processes match your filter." />
	{:else}
		<div class="rounded-md border border-[#263244] bg-[#121821] overflow-x-auto">
			<div class="border-b border-[#263244] px-4 py-2.5 text-xs text-[#9FB0C3]">
				Showing {items.length} of {totalProcesses} running processes
			</div>
			<table class="w-full text-left text-sm">
				<thead class="border-b border-[#263244] bg-[#0B0F14]/60 text-xs text-[#9FB0C3]">
					<tr>
						<th class="px-4 py-3 font-medium">PID</th>
						<th class="px-4 py-3 font-medium">Process</th>
						<th class="px-4 py-3 font-medium">User</th>
						<th class="px-4 py-3 font-medium">CPU</th>
						<th class="px-4 py-3 font-medium">RSS</th>
						<th class="px-4 py-3 font-medium">Actions</th>
					</tr>
				</thead>
				<tbody class="divide-y divide-[#263244]">
					{#each items as p}
						<tr class="hover:bg-[#192230]/50">
							<td class="px-4 py-2.5 font-mono text-xs text-[#22D3EE]">{p.pid}</td>
							<td class="px-4 py-2.5">
								<div class="font-medium text-[#E6EDF3]">{p.name}</div>
								<div class="font-mono text-xs text-[#9FB0C3] max-w-md truncate">{p.cmdline}</div>
							</td>
							<td class="px-4 py-2.5 font-mono text-xs text-[#9FB0C3]">{p.username || '-'}</td>
							<td class="px-4 py-2.5 font-mono text-xs text-[#E6EDF3]">{p.cpu_percent}%</td>
							<td class="px-4 py-2.5 font-mono text-xs text-[#E6EDF3]">{formatBytes(p.rss_bytes)}</td>
							<td class="px-4 py-2.5">
								{#if canSignal}
									<div class="flex items-center gap-2">
										<button
											type="button"
											onclick={() => sendSignal(p.pid, 'TERM')}
											class="min-h-11 rounded border border-[#F59E0B]/40 bg-[#0B0F14] px-2.5 py-1 text-xs text-[#FDE68A]"
										>
											TERM
										</button>
										<button
											type="button"
											onclick={() => sendSignal(p.pid, 'KILL')}
											class="min-h-11 rounded border border-[#EF4444]/40 bg-[#0B0F14] px-2.5 py-1 text-xs text-[#FCA5A5]"
										>
											KILL
										</button>
									</div>
								{:else}
									<span class="text-xs text-[#9FB0C3]">Read-only</span>
								{/if}
							</td>
						</tr>
					{/each}
				</tbody>
			</table>
		</div>
	{/if}
</AppShell>
