<script lang="ts">
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import AppShell from '$lib/components/AppShell.svelte';
	import StatePanel from '$lib/components/StatePanel.svelte';
	import { apiFetch } from '$lib/api';
	import { formatBytes } from '$lib/format';
	import { authState } from '$lib/stores/auth.svelte';

	interface InterfaceInfo {
		name: string;
		is_up: boolean;
		speed_mbps: number;
		mtu: number;
		mac: string | null;
		addresses: Array<{ family: string; address: string; netmask: string }>;
		bytes_recv: number;
		bytes_sent: number;
	}

	interface RouteInfo {
		dst: string;
		gateway: string;
		dev: string;
		protocol: string;
	}

	interface ListenerInfo {
		proto: string;
		address: string;
		port: number;
		pid: number | null;
	}

	let loading = $state(true);
	let error = $state('');
	let interfaces = $state<InterfaceInfo[]>([]);
	let routes = $state<RouteInfo[]>([]);
	let dns = $state<{ nameservers: string[]; search: string[] }>({ nameservers: [], search: [] });
	let listeners = $state<ListenerInfo[]>([]);

	let diagTool = $state<'ping' | 'tracepath' | 'tcp_check'>('ping');
	let diagTarget = $state('1.1.1.1');
	let diagPort = $state(443);
	let runningDiag = $state(false);
	let diagResult = $state<{ output: string; returncode: number } | null>(null);
	let diagError = $state('');

	const canRunDiag = $derived(authState.user?.role === 'admin' || authState.user?.role === 'operator');

	async function loadOverview() {
		loading = true;
		error = '';
		try {
			const res = await apiFetch<{
				interfaces: InterfaceInfo[];
				routes: RouteInfo[];
				dns: { nameservers: string[]; search: string[] };
				listening_ports: ListenerInfo[];
			}>('/network/overview');
			interfaces = res.interfaces;
			routes = res.routes;
			dns = res.dns;
			listeners = res.listening_ports;
		} catch (err) {
			error = err instanceof Error ? err.message : 'Unable to read network configuration.';
		} finally {
			loading = false;
		}
	}

	async function runDiagnostics(event: SubmitEvent) {
		event.preventDefault();
		runningDiag = true;
		diagError = '';
		diagResult = null;
		try {
			diagResult = await apiFetch<{ output: string; returncode: number }>('/network/diagnostics', {
				method: 'POST',
				body: JSON.stringify({
					tool: diagTool,
					target: diagTarget.trim(),
					port: diagTool === 'tcp_check' ? diagPort : null,
					count: 4
				})
			});
		} catch (err) {
			diagError = err instanceof Error ? err.message : 'Diagnostic check failed.';
		} finally {
			runningDiag = false;
		}
	}

	onMount(async () => {
		const status = await authState.refresh();
		if (!status?.authenticated) {
			goto('/login');
			return;
		}
		await loadOverview();
	});
</script>

<AppShell title="Network Center" subtitle="Interfaces, routing table, DNS resolvers, listening sockets, and diagnostics.">
	{#if loading}
		<StatePanel kind="loading" title="Inspecting network stack" message="Reading interfaces, sockets, and DNS resolvers..." />
	{:else if error}
		<StatePanel kind="error" title="Network inspection failed" message={error} actionLabel="Retry" onAction={loadOverview} />
	{:else}
		<!-- Diagnostics runner -->
		<section class="rounded-md border border-[#263244] bg-[#121821] p-5 space-y-4">
			<div class="flex items-center justify-between gap-2">
				<h2 class="text-base font-semibold text-[#E6EDF3]">Connectivity Diagnostics</h2>
				<button
					type="button"
					onclick={loadOverview}
					class="min-h-11 rounded border border-[#263244] bg-[#0B0F14] px-3 py-1.5 text-xs text-[#9FB0C3] hover:text-[#E6EDF3]"
				>
					Refresh Network State
				</button>
			</div>

			{#if canRunDiag}
				<form onsubmit={runDiagnostics} class="grid gap-3 sm:grid-cols-4">
					<div>
						<label for="diag-tool" class="block text-xs font-medium text-[#9FB0C3] mb-1">Probe</label>
						<select
							id="diag-tool"
							bind:value={diagTool}
							class="w-full min-h-11 rounded border border-[#263244] bg-[#0B0F14] px-3 py-2 text-sm text-[#E6EDF3]"
						>
							<option value="ping">ICMP Ping</option>
							<option value="tracepath">Tracepath</option>
							<option value="tcp_check">TCP Port Probe</option>
						</select>
					</div>
					<div class={diagTool === 'tcp_check' ? '' : 'sm:col-span-2'}>
						<label for="diag-target" class="block text-xs font-medium text-[#9FB0C3] mb-1">Target IP or Hostname</label>
						<input
							id="diag-target"
							type="text"
							bind:value={diagTarget}
							required
							class="w-full min-h-11 rounded border border-[#263244] bg-[#0B0F14] px-3 py-2 font-mono text-sm text-[#E6EDF3]"
						/>
					</div>
					{#if diagTool === 'tcp_check'}
						<div>
							<label for="diag-port" class="block text-xs font-medium text-[#9FB0C3] mb-1">TCP Port</label>
							<input
								id="diag-port"
								type="number"
								min={1}
								max={65535}
								bind:value={diagPort}
								required
								class="w-full min-h-11 rounded border border-[#263244] bg-[#0B0F14] px-3 py-2 font-mono text-sm text-[#E6EDF3]"
							/>
						</div>
					{/if}
					<div class="flex items-end">
						<button
							type="submit"
							disabled={runningDiag}
							class="w-full min-h-11 rounded bg-[#22D3EE] px-4 py-2 text-sm font-semibold text-[#0B0F14] hover:bg-[#22D3EE]/90 disabled:opacity-40"
						>
							{runningDiag ? 'Probing...' : 'Run Probe'}
						</button>
					</div>
				</form>
			{:else}
				<p class="text-xs text-[#9FB0C3]">Operator or administrator role required to run active probes.</p>
			{/if}

			{#if diagError}
				<div role="alert" class="rounded border border-[#EF4444]/50 bg-[#EF4444]/10 p-3 text-sm text-[#FCA5A5]">
					{diagError}
				</div>
			{/if}

			{#if diagResult}
				<pre class="max-h-56 overflow-auto rounded border border-[#263244] bg-[#0B0F14] p-3 font-mono text-xs text-[#E6EDF3] whitespace-pre-wrap">{diagResult.output}</pre>
			{/if}
		</section>

		<!-- Interfaces -->
		<section class="rounded-md border border-[#263244] bg-[#121821] p-5 space-y-3">
			<h2 class="text-base font-semibold text-[#E6EDF3]">Network Interfaces</h2>
			<div class="grid gap-3 md:grid-cols-2">
				{#each interfaces as iface}
					<div class="rounded border border-[#263244] bg-[#0B0F14] p-3.5 text-xs space-y-1.5">
						<div class="flex items-center justify-between">
							<span class="font-mono text-sm font-semibold text-[#E6EDF3]">{iface.name}</span>
							<span class="rounded px-2 py-0.5 font-mono {iface.is_up ? 'bg-[#10B981]/15 text-[#10B981]' : 'bg-[#192230] text-[#9FB0C3]'}">
								{iface.is_up ? 'UP' : 'DOWN'}
							</span>
						</div>
						{#if iface.mac}
							<div class="font-mono text-[#9FB0C3]">MAC: {iface.mac} · MTU {iface.mtu}</div>
						{/if}
						{#each iface.addresses as addr}
							<div class="font-mono text-[#22D3EE]">
								{addr.family}: {addr.address}{addr.netmask ? ` / ${addr.netmask}` : ''}
							</div>
						{/each}
						<div class="font-mono text-[#9FB0C3] pt-1">
							RX {formatBytes(iface.bytes_recv)} · TX {formatBytes(iface.bytes_sent)}
						</div>
					</div>
				{/each}
			</div>
		</section>

		<!-- DNS, Routes, and Listening Ports -->
		<div class="grid gap-6 lg:grid-cols-2">
			<section class="rounded-md border border-[#263244] bg-[#121821] p-5 space-y-4">
				<h2 class="text-base font-semibold text-[#E6EDF3]">DNS & Routing Table</h2>
				<div class="rounded border border-[#263244] bg-[#0B0F14] p-3 text-xs space-y-1">
					<div class="text-[#9FB0C3]">Nameservers</div>
					<div class="font-mono text-[#E6EDF3]">
						{dns.nameservers.length > 0 ? dns.nameservers.join(', ') : 'None configured in /etc/resolv.conf'}
					</div>
				</div>
				{#if routes.length === 0}
					<p class="text-xs text-[#9FB0C3]">No kernel routes reported (iproute2 unavailable or empty).</p>
				{:else}
					<div class="overflow-x-auto">
						<table class="w-full text-left font-mono text-xs">
							<thead class="border-b border-[#263244] text-[#9FB0C3]">
								<tr>
									<th class="py-2 pr-3">Destination</th>
									<th class="py-2 pr-3">Gateway</th>
									<th class="py-2">Device</th>
								</tr>
							</thead>
							<tbody class="divide-y divide-[#263244]">
								{#each routes as r}
									<tr>
										<td class="py-2 pr-3 text-[#E6EDF3]">{r.dst}</td>
										<td class="py-2 pr-3 text-[#22D3EE]">{r.gateway}</td>
										<td class="py-2 text-[#9FB0C3]">{r.dev}</td>
									</tr>
								{/each}
							</tbody>
						</table>
					</div>
				{/if}
			</section>

			<section class="rounded-md border border-[#263244] bg-[#121821] p-5 space-y-3">
				<h2 class="text-base font-semibold text-[#E6EDF3]">Listening TCP Sockets</h2>
				{#if listeners.length === 0}
					<p class="text-xs text-[#9FB0C3]">No listening sockets visible to current process privileges.</p>
				{:else}
					<div class="max-h-72 overflow-auto">
						<table class="w-full text-left font-mono text-xs">
							<thead class="border-b border-[#263244] text-[#9FB0C3]">
								<tr>
									<th class="py-2 pr-3">Proto</th>
									<th class="py-2 pr-3">Bind Address</th>
									<th class="py-2 pr-3">Port</th>
									<th class="py-2">PID</th>
								</tr>
							</thead>
							<tbody class="divide-y divide-[#263244]">
								{#each listeners as l}
									<tr>
										<td class="py-2 pr-3 text-[#9FB0C3]">{l.proto}</td>
										<td class="py-2 pr-3 text-[#E6EDF3]">{l.address}</td>
										<td class="py-2 pr-3 text-[#22D3EE]">{l.port}</td>
										<td class="py-2 text-[#9FB0C3]">{l.pid ?? '-'}</td>
									</tr>
								{/each}
							</tbody>
						</table>
					</div>
				{/if}
			</section>
		</div>
	{/if}
</AppShell>
