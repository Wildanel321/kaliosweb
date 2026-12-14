<script lang="ts">
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import AppShell from '$lib/components/AppShell.svelte';
	import StatePanel from '$lib/components/StatePanel.svelte';
	import { apiFetch } from '$lib/api';
	import { authState } from '$lib/stores/auth.svelte';

	interface DockerContainer {
		ID: string;
		Names: string;
		Image: string;
		State: string;
		Status: string;
	}

	interface DockerImage {
		Repository: string;
		Tag: string;
		Size: string;
	}

	let loading = $state(true);
	let error = $state('');
	let feedback = $state('');
	let enabled = $state(false);
	let dockerInstalled = $state(false);
	let daemonRunning = $state(false);
	let memoryWarning = $state<string | null>(null);
	let containers = $state<DockerContainer[]>([]);
	let images = $state<DockerImage[]>([]);
	let logsOutput = $state<{ target: string; logs: string } | null>(null);

	const canControlContainers = $derived(authState.user?.role === 'admin' || authState.user?.role === 'operator');

	async function loadStatus() {
		loading = true;
		error = '';
		try {
			const res = await apiFetch<{
				enabled: boolean;
				docker_installed: boolean;
				daemon_running: boolean;
				memory_warning: string | null;
				error?: string;
				containers: DockerContainer[];
				images: DockerImage[];
			}>('/docker/status');
			enabled = res.enabled;
			dockerInstalled = res.docker_installed;
			daemonRunning = res.daemon_running;
			memoryWarning = res.memory_warning;
			containers = res.containers ?? [];
			images = res.images ?? [];
			if (res.error) feedback = res.error;
		} catch (err) {
			error = err instanceof Error ? err.message : 'Unable to query Docker Labs.';
		} finally {
			loading = false;
		}
	}

	async function toggleEngine(op: 'start' | 'stop') {
		feedback = '';
		try {
			await apiFetch(`/docker/engine/${op}`, { method: 'POST' });
			feedback = op === 'start' ? 'Docker Labs enabled.' : 'Docker Labs stopped and disabled.';
			await loadStatus();
		} catch (err) {
			feedback = err instanceof Error ? err.message : `Failed to ${op} Docker engine.`;
		}
	}

	async function containerAction(name: string, op: 'start' | 'stop' | 'restart' | 'rm') {
		feedback = '';
		try {
			await apiFetch(`/docker/containers/${encodeURIComponent(name)}/${op}`, { method: 'POST' });
			feedback = `Executed ${op} on container ${name}.`;
			await loadStatus();
		} catch (err) {
			feedback = err instanceof Error ? err.message : `Container ${op} failed.`;
		}
	}

	async function viewLogs(name: string) {
		feedback = '';
		try {
			logsOutput = await apiFetch<{ target: string; logs: string }>(
				`/docker/containers/${encodeURIComponent(name)}/logs?lines=120`
			);
		} catch (err) {
			feedback = err instanceof Error ? err.message : 'Unable to fetch container logs.';
		}
	}

	onMount(async () => {
		const status = await authState.refresh();
		if (!status?.authenticated) {
			goto('/login');
			return;
		}
		await loadStatus();
	});
</script>

<svelte:window
	onkeydown={(e) => {
		if (e.key === 'Escape') logsOutput = null;
	}}
/>

<AppShell title="Docker Labs" subtitle="Optional container management (disabled by default to conserve 2 GB RAM).">
	{#if loading}
		<StatePanel kind="loading" title="Checking Docker engine" message="Inspecting runtime policy and daemon state..." />
	{:else if error}
		<StatePanel kind="error" title="Docker Labs error" message={error} actionLabel="Retry" onAction={loadStatus} />
	{:else}
		{#if memoryWarning}
			<div role="status" class="rounded border border-[#F59E0B]/50 bg-[#F59E0B]/10 px-4 py-3 text-sm text-[#FDE68A]">
				{memoryWarning}
			</div>
		{/if}

		{#if feedback}
			<div role="status" class="rounded border border-[#22D3EE]/40 bg-[#121821] px-4 py-3 text-sm text-[#E6EDF3]">
				{feedback}
			</div>
		{/if}

		<div class="flex flex-wrap items-center justify-between gap-3 rounded-md border border-[#263244] bg-[#121821] p-4">
			<div class="space-y-1 text-xs">
				<div class="font-mono text-[#E6EDF3]">
					Policy: {enabled ? 'Enabled' : 'Disabled'} · Binary: {dockerInstalled ? 'Installed' : 'Not installed'} · Daemon: {daemonRunning ? 'Running' : 'Stopped'}
				</div>
			</div>
			{#if authState.user?.role === 'admin'}
				<div class="flex gap-2">
					{#if !enabled}
						<button
							type="button"
							onclick={() => toggleEngine('start')}
							class="min-h-11 rounded bg-[#22D3EE] px-4 py-2 text-xs font-semibold text-[#0B0F14]"
						>
							Enable & Start Docker
						</button>
					{:else}
						<button
							type="button"
							onclick={() => toggleEngine('stop')}
							class="min-h-11 rounded border border-[#EF4444]/50 bg-[#0B0F14] px-4 py-2 text-xs font-medium text-[#FCA5A5]"
						>
							Stop & Disable Docker
						</button>
					{/if}
				</div>
			{/if}
		</div>

		{#if logsOutput}
			<section class="rounded-md border border-[#263244] bg-[#121821] p-4 space-y-2">
				<div class="flex items-center justify-between">
					<h2 class="font-mono text-xs font-semibold text-[#22D3EE]">Logs: {logsOutput.target}</h2>
					<button
						type="button"
						onclick={() => (logsOutput = null)}
						class="min-h-11 rounded border border-[#263244] px-3 py-1 text-xs text-[#E6EDF3]"
					>
						Close
					</button>
				</div>
				<pre class="max-h-72 overflow-auto rounded bg-[#0B0F14] p-3 font-mono text-xs text-[#E6EDF3] whitespace-pre-wrap">{logsOutput.logs || 'No container log output.'}</pre>
			</section>
		{/if}

		{#if !enabled}
			<StatePanel
				kind="empty"
				title="Docker Labs is disabled"
				message="Docker stays inactive by default to reserve memory for Kali tools and PTY sessions. An administrator can enable it above."
			/>
		{:else if containers.length === 0}
			<StatePanel
				kind="empty"
				title="No containers found"
				message="Docker engine is enabled, with 0 containers currently registered."
			/>
		{:else}
			<div class="rounded-md border border-[#263244] bg-[#121821] overflow-x-auto">
				<table class="w-full text-left text-sm">
					<thead class="border-b border-[#263244] bg-[#0B0F14]/60 text-xs text-[#9FB0C3]">
						<tr>
							<th class="px-4 py-3 font-medium">Container</th>
							<th class="px-4 py-3 font-medium">Image</th>
							<th class="px-4 py-3 font-medium">State</th>
							<th class="px-4 py-3 font-medium">Actions</th>
						</tr>
					</thead>
					<tbody class="divide-y divide-[#263244]">
						{#each containers as c}
							<tr class="hover:bg-[#192230]/50">
								<td class="px-4 py-2.5 font-mono text-xs text-[#E6EDF3]">{c.Names}</td>
								<td class="px-4 py-2.5 font-mono text-xs text-[#9FB0C3]">{c.Image}</td>
								<td class="px-4 py-2.5 font-mono text-xs text-[#22D3EE]">{c.Status}</td>
								<td class="px-4 py-2.5">
									<div class="flex flex-wrap gap-2">
										<button
											type="button"
											onclick={() => viewLogs(c.Names)}
											class="min-h-11 rounded border border-[#263244] bg-[#0B0F14] px-2.5 py-1 text-xs text-[#E6EDF3]"
										>
											Logs
										</button>
										{#if canControlContainers}
											<button
												type="button"
												onclick={() => containerAction(c.Names, c.State === 'running' ? 'stop' : 'start')}
												class="min-h-11 rounded border border-[#263244] bg-[#0B0F14] px-2.5 py-1 text-xs text-[#22D3EE]"
											>
												{c.State === 'running' ? 'Stop' : 'Start'}
											</button>
											<button
												type="button"
												onclick={() => containerAction(c.Names, 'restart')}
												class="min-h-11 rounded border border-[#263244] bg-[#0B0F14] px-2.5 py-1 text-xs text-[#E6EDF3]"
											>
												Restart
											</button>
											<button
												type="button"
												onclick={() => containerAction(c.Names, 'rm')}
												class="min-h-11 rounded border border-[#EF4444]/40 bg-[#0B0F14] px-2.5 py-1 text-xs text-[#FCA5A5]"
											>
												Remove
											</button>
										{/if}
									</div>
								</td>
							</tr>
						{/each}
					</tbody>
				</table>
			</div>
		{/if}

		{#if enabled && images.length > 0}
			<section class="rounded-md border border-[#263244] bg-[#121821] p-4 space-y-2">
				<h2 class="text-sm font-semibold text-[#E6EDF3]">Local Images ({images.length})</h2>
				<div class="grid gap-2 sm:grid-cols-2">
					{#each images as img}
						<div class="rounded border border-[#263244] bg-[#0B0F14] px-3 py-2 font-mono text-xs flex justify-between">
							<span class="text-[#E6EDF3] truncate">{img.Repository}:{img.Tag}</span>
							<span class="text-[#9FB0C3] shrink-0">{img.Size}</span>
						</div>
					{/each}
				</div>
			</section>
		{/if}
	{/if}
</AppShell>
