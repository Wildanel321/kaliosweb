<script lang="ts">
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import AppShell from '$lib/components/AppShell.svelte';
	import StatePanel from '$lib/components/StatePanel.svelte';
	import { apiFetch } from '$lib/api';
	import { authState } from '$lib/stores/auth.svelte';

	interface AuditEntry {
		id: number;
		timestamp: string;
		username: string;
		module: string;
		action: string;
		target: string;
		status: 'success' | 'failure' | 'denied';
		ip_address: string;
		details: string;
	}

	let loading = $state(true);
	let error = $state('');
	let items = $state<AuditEntry[]>([]);
	let total = $state(0);
	let moduleFilter = $state('');
	let statusFilter = $state('');
	let search = $state('');

	async function loadLogs() {
		loading = true;
		error = '';
		try {
			const params = new URLSearchParams({ limit: '100' });
			if (moduleFilter) params.set('module', moduleFilter);
			if (statusFilter) params.set('status', statusFilter);
			if (search.trim()) params.set('search', search.trim());
			const res = await apiFetch<{ total: number; items: AuditEntry[] }>(`/audit?${params}`);
			items = res.items;
			total = res.total;
		} catch (err) {
			error = err instanceof Error ? err.message : 'Unable to load activity logs.';
		} finally {
			loading = false;
		}
	}

	onMount(async () => {
		const status = await authState.refresh();
		if (!status?.authenticated) {
			goto('/login');
			return;
		}
		await loadLogs();
	});
</script>

<AppShell title="Activity Logs" subtitle="Persistent audit trail of administrative and operational actions.">
	<form
		onsubmit={(e) => {
			e.preventDefault();
			loadLogs();
		}}
		class="grid gap-3 rounded-md border border-[#263244] bg-[#121821] p-4 sm:grid-cols-4"
	>
		<div>
			<label for="audit-search" class="block text-xs font-medium text-[#9FB0C3] mb-1">Search</label>
			<input
				id="audit-search"
				type="text"
				bind:value={search}
				placeholder="User, action, target..."
				class="w-full min-h-11 rounded border border-[#263244] bg-[#0B0F14] px-3 py-2 text-sm text-[#E6EDF3]"
			/>
		</div>
		<div>
			<label for="audit-module" class="block text-xs font-medium text-[#9FB0C3] mb-1">Module</label>
			<select
				id="audit-module"
				bind:value={moduleFilter}
				class="w-full min-h-11 rounded border border-[#263244] bg-[#0B0F14] px-3 py-2 text-sm text-[#E6EDF3]"
			>
				<option value="">All modules</option>
				<option value="auth">auth</option>
				<option value="settings">settings</option>
				<option value="terminal">terminal</option>
				<option value="files">files</option>
				<option value="tools">tools</option>
				<option value="packages">packages</option>
				<option value="processes">processes</option>
				<option value="services">services</option>
				<option value="network">network</option>
				<option value="docker">docker</option>
			</select>
		</div>
		<div>
			<label for="audit-status" class="block text-xs font-medium text-[#9FB0C3] mb-1">Outcome</label>
			<select
				id="audit-status"
				bind:value={statusFilter}
				class="w-full min-h-11 rounded border border-[#263244] bg-[#0B0F14] px-3 py-2 text-sm text-[#E6EDF3]"
			>
				<option value="">All outcomes</option>
				<option value="success">success</option>
				<option value="failure">failure</option>
				<option value="denied">denied</option>
			</select>
		</div>
		<div class="flex items-end">
			<button
				type="submit"
				class="w-full min-h-11 rounded bg-[#22D3EE] px-4 py-2 text-sm font-semibold text-[#0B0F14] hover:bg-[#22D3EE]/90"
			>
				Apply Filter
			</button>
		</div>
	</form>

	{#if loading}
		<StatePanel kind="loading" title="Loading audit trail" message="Querying SQLite activity logs..." />
	{:else if error}
		<StatePanel kind="error" title="Failed to load logs" message={error} actionLabel="Retry" onAction={loadLogs} />
	{:else if items.length === 0}
		<StatePanel
			kind="empty"
			title="No matching activity entries"
			message="No audit events match the active filters."
			actionLabel="Reset Filters"
			onAction={() => {
				search = '';
				moduleFilter = '';
				statusFilter = '';
				loadLogs();
			}}
		/>
	{:else}
		<div class="rounded-md border border-[#263244] bg-[#121821] overflow-x-auto">
			<div class="border-b border-[#263244] px-4 py-2.5 text-xs text-[#9FB0C3]">
				Showing {items.length} of {total} recorded events
			</div>
			<table class="w-full text-left text-sm">
				<thead class="border-b border-[#263244] bg-[#0B0F14]/60 text-xs text-[#9FB0C3]">
					<tr>
						<th class="px-4 py-3 font-medium">Timestamp (UTC)</th>
						<th class="px-4 py-3 font-medium">Operator</th>
						<th class="px-4 py-3 font-medium">Module / Action</th>
						<th class="px-4 py-3 font-medium">Target</th>
						<th class="px-4 py-3 font-medium">Status</th>
						<th class="px-4 py-3 font-medium">Details</th>
					</tr>
				</thead>
				<tbody class="divide-y divide-[#263244]">
					{#each items as entry}
						<tr class="hover:bg-[#192230]/50">
							<td class="px-4 py-3 font-mono text-xs text-[#9FB0C3] whitespace-nowrap">{entry.timestamp}</td>
							<td class="px-4 py-3 font-medium text-[#E6EDF3]">{entry.username}</td>
							<td class="px-4 py-3 font-mono text-xs text-[#E6EDF3]">{entry.module}.{entry.action}</td>
							<td class="px-4 py-3 font-mono text-xs text-[#9FB0C3]">{entry.target || '-'}</td>
							<td class="px-4 py-3">
								<span
									class="inline-block rounded px-2 py-0.5 font-mono text-xs {entry.status === 'success'
										? 'bg-[#10B981]/15 text-[#10B981]'
										: entry.status === 'denied'
											? 'bg-[#F59E0B]/15 text-[#F59E0B]'
											: 'bg-[#EF4444]/15 text-[#FCA5A5]'}"
								>
									{entry.status}
								</span>
							</td>
							<td class="px-4 py-3 text-xs text-[#9FB0C3]">{entry.details || '-'}</td>
						</tr>
					{/each}
				</tbody>
			</table>
		</div>
	{/if}
</AppShell>
