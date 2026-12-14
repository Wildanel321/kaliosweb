<script lang="ts">
	import { onDestroy, onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import AppShell from '$lib/components/AppShell.svelte';
	import SparkChart, { type HistorySample } from '$lib/components/SparkChart.svelte';
	import StatePanel from '$lib/components/StatePanel.svelte';
	import { apiFetch, buildWsUrl } from '$lib/api';
	import { formatBytes, formatDuration, formatRate } from '$lib/format';
	import { authState } from '$lib/stores/auth.svelte';

	interface PartitionInfo {
		device: string;
		mountpoint: string;
		fstype: string;
		total_bytes: number;
		used_bytes: number;
		free_bytes: number;
		percent: number;
	}

	interface Snapshot {
		timestamp: string;
		interval_seconds: number;
		host: {
			hostname: string;
			os: string;
			arch: string;
			uptime_seconds: number;
		};
		cpu: {
			percent: number;
			cores_logical: number;
			cores_physical: number;
			per_core: number[];
			load_avg: number[] | null;
		};
		memory: {
			total_bytes: number;
			used_bytes: number;
			available_bytes: number;
			percent: number;
			swap_total_bytes: number;
			swap_used_bytes: number;
			swap_percent: number;
		};
		disk: {
			root_total_bytes: number;
			root_used_bytes: number;
			root_free_bytes: number;
			root_percent: number;
			partitions: PartitionInfo[];
		};
		network: {
			bytes_sent: number;
			bytes_recv: number;
			rx_bytes_per_sec: number;
			tx_bytes_per_sec: number;
		};
		warnings: Array<{ resource: string; level: string; message: string }>;
	}

	let loading = $state(true);
	let error = $state('');
	let snapshot = $state<Snapshot | null>(null);
	let history = $state<HistorySample[]>([]);
	let streamPaused = $state(false);
	let streamState = $state<'connecting' | 'live' | 'paused' | 'disconnected'>('connecting');
	let ws: WebSocket | null = null;

	function closeStream() {
		if (ws) {
			ws.close();
			ws = null;
		}
	}

	function connectStream() {
		closeStream();
		if (streamPaused) {
			streamState = 'paused';
			return;
		}
		streamState = 'connecting';
		const socket = new WebSocket(buildWsUrl('/ws/monitoring'));
		ws = socket;

		socket.onopen = () => {
			streamState = 'live';
		};

		socket.onmessage = (event) => {
			try {
				const msg = JSON.parse(event.data);
				if (msg.type === 'telemetry') {
					snapshot = msg.snapshot;
					history = msg.history ?? [];
					loading = false;
					error = '';
				}
			} catch {
				// Ignore malformed telemetry frame
			}
		};

		socket.onerror = () => {
			streamState = 'disconnected';
		};

		socket.onclose = () => {
			if (!streamPaused) {
				streamState = 'disconnected';
			}
		};
	}

	async function loadInitial() {
		loading = true;
		error = '';
		try {
			const res = await apiFetch<{ snapshot: Snapshot; history: HistorySample[] }>('/monitoring/snapshot');
			snapshot = res.snapshot;
			history = res.history;
			connectStream();
		} catch (err) {
			error = err instanceof Error ? err.message : 'Unable to read system telemetry.';
		} finally {
			loading = false;
		}
	}

	function toggleStream() {
		streamPaused = !streamPaused;
		if (streamPaused) {
			closeStream();
			streamState = 'paused';
		} else {
			connectStream();
		}
	}

	onMount(async () => {
		const status = await authState.refresh();
		if (!status?.authenticated) {
			goto('/login');
			return;
		}
		await loadInitial();
	});

	onDestroy(() => {
		closeStream();
	});
</script>

<AppShell
	title="System Dashboard"
	subtitle={snapshot
		? `${snapshot.host.hostname} · ${snapshot.host.os} (${snapshot.host.arch})`
		: 'Live host telemetry via psutil'}
>
	{#if loading}
		<StatePanel kind="loading" title="Collecting host telemetry" message="Sampling CPU, memory, disk, and network interfaces..." />
	{:else if error}
		<StatePanel kind="error" title="Telemetry unavailable" message={error} actionLabel="Retry" onAction={loadInitial} />
	{:else if !snapshot}
		<StatePanel kind="empty" title="No telemetry recorded" message="Start monitoring stream to view host metrics." actionLabel="Load Snapshot" onAction={loadInitial} />
	{:else}
		<!-- Stream control bar & active alerts -->
		<div class="flex flex-wrap items-center justify-between gap-3 rounded-md border border-[#263244] bg-[#121821] px-4 py-3">
			<div class="flex flex-wrap items-center gap-3 text-xs">
				<span class="inline-flex items-center gap-2 font-mono text-[#E6EDF3]">
					<span
						class="inline-block h-2 w-2 rounded-full {streamState === 'live'
							? 'bg-[#10B981]'
							: streamState === 'paused'
								? 'bg-[#F59E0B]'
								: 'bg-[#EF4444]'}"
						aria-hidden="true"
					></span>
					Stream: {streamState}
				</span>
				<span class="text-[#9FB0C3]">Interval: {snapshot.interval_seconds}s</span>
				<span class="font-mono text-[#9FB0C3]">Uptime: {formatDuration(snapshot.host.uptime_seconds)}</span>
			</div>
			<div class="flex items-center gap-2">
				<button
					type="button"
					onclick={toggleStream}
					class="min-h-11 rounded border border-[#263244] bg-[#192230] px-3 py-1.5 text-xs font-medium text-[#E6EDF3] hover:border-[#22D3EE]"
				>
					{streamPaused ? 'Resume Stream' : 'Pause Stream'}
				</button>
				<button
					type="button"
					onclick={loadInitial}
					class="min-h-11 rounded border border-[#263244] bg-[#0B0F14] px-3 py-1.5 text-xs font-medium text-[#9FB0C3] hover:text-[#E6EDF3]"
				>
					Refresh Now
				</button>
			</div>
		</div>

		{#if snapshot.warnings.length > 0}
			<div role="alert" class="rounded-md border border-[#F59E0B]/60 bg-[#F59E0B]/10 p-4 space-y-1">
				<div class="text-sm font-semibold text-[#FDE68A]">Resource Threshold Warnings</div>
				{#each snapshot.warnings as warn}
					<p class="text-sm text-[#E6EDF3]">
						<span class="font-mono text-xs uppercase text-[#F59E0B]">[{warn.level}]</span>
						{warn.message}
					</p>
				{/each}
			</div>
		{/if}

		<!-- Primary focal point: CPU & Memory time series + Load details -->
		<div class="grid gap-6 lg:grid-cols-[2fr_1fr]">
			<section class="rounded-md border border-[#263244] bg-[#121821] p-5">
				<div class="flex flex-wrap items-baseline justify-between gap-2 mb-4">
					<h2 class="text-base font-semibold text-[#E6EDF3]">
						CPU and Memory Load, recent samples
					</h2>
					<div class="font-mono text-xs text-[#9FB0C3]">
						CPU {snapshot.cpu.percent}% · RAM {snapshot.memory.percent}%
					</div>
				</div>
				<SparkChart samples={history} />
			</section>

			<section class="rounded-md border border-[#263244] bg-[#121821] p-5 space-y-4">
				<h2 class="text-base font-semibold text-[#E6EDF3]">Compute & Memory</h2>
				<div class="space-y-3 text-sm">
					<div>
						<div class="flex justify-between text-xs text-[#9FB0C3] mb-1">
							<span>CPU ({snapshot.cpu.cores_logical} logical / {snapshot.cpu.cores_physical} physical)</span>
							<span class="font-mono text-[#E6EDF3]">{snapshot.cpu.percent}%</span>
						</div>
						<div class="h-2 rounded bg-[#0B0F14] overflow-hidden">
							<div class="h-full bg-[#22D3EE]" style="width: {Math.min(100, snapshot.cpu.percent)}%"></div>
						</div>
					</div>

					<div>
						<div class="flex justify-between text-xs text-[#9FB0C3] mb-1">
							<span>RAM ({formatBytes(snapshot.memory.used_bytes)} / {formatBytes(snapshot.memory.total_bytes)})</span>
							<span class="font-mono text-[#E6EDF3]">{snapshot.memory.percent}%</span>
						</div>
						<div class="h-2 rounded bg-[#0B0F14] overflow-hidden">
							<div class="h-full bg-[#10B981]" style="width: {Math.min(100, snapshot.memory.percent)}%"></div>
						</div>
					</div>

					<div>
						<div class="flex justify-between text-xs text-[#9FB0C3] mb-1">
							<span>Swap ({formatBytes(snapshot.memory.swap_used_bytes)} / {formatBytes(snapshot.memory.swap_total_bytes)})</span>
							<span class="font-mono text-[#E6EDF3]">{snapshot.memory.swap_percent}%</span>
						</div>
						<div class="h-2 rounded bg-[#0B0F14] overflow-hidden">
							<div class="h-full bg-[#F59E0B]" style="width: {Math.min(100, snapshot.memory.swap_percent)}%"></div>
						</div>
					</div>

					{#if snapshot.cpu.load_avg}
						<div class="pt-2 border-t border-[#263244] flex justify-between text-xs">
							<span class="text-[#9FB0C3]">Load average (1m / 5m / 15m)</span>
							<span class="font-mono text-[#E6EDF3]">{snapshot.cpu.load_avg.join(' / ')}</span>
						</div>
					{/if}
				</div>
			</section>
		</div>

		<!-- Secondary row: Storage & Network throughput -->
		<div class="grid gap-6 md:grid-cols-2">
			<section class="rounded-md border border-[#263244] bg-[#121821] p-5 space-y-3">
				<div class="flex items-baseline justify-between">
					<h2 class="text-base font-semibold text-[#E6EDF3]">Storage Partitions</h2>
					<span class="font-mono text-xs text-[#9FB0C3]">
						Root {snapshot.disk.root_percent}% ({formatBytes(snapshot.disk.root_free_bytes)} free)
					</span>
				</div>
				<div class="space-y-2.5">
					{#each snapshot.disk.partitions as part}
						<div class="rounded border border-[#263244] bg-[#0B0F14] p-3 text-xs">
							<div class="flex justify-between gap-2 font-mono">
								<span class="text-[#E6EDF3] truncate">{part.mountpoint} ({part.fstype})</span>
								<span class="text-[#9FB0C3] shrink-0">{part.percent}%</span>
							</div>
							<div class="mt-1 text-[#9FB0C3] font-mono">
								{formatBytes(part.used_bytes)} used of {formatBytes(part.total_bytes)}
							</div>
						</div>
					{/each}
				</div>
			</section>

			<section class="rounded-md border border-[#263244] bg-[#121821] p-5 space-y-4">
				<h2 class="text-base font-semibold text-[#E6EDF3]">Network Throughput</h2>
				<div class="grid grid-cols-2 gap-4">
					<div class="rounded border border-[#263244] bg-[#0B0F14] p-3">
						<div class="text-xs text-[#9FB0C3]">Receive Rate (RX)</div>
						<div class="mt-1 font-mono text-lg font-semibold text-[#22D3EE]">
							{formatRate(snapshot.network.rx_bytes_per_sec)}
						</div>
						<div class="mt-1 font-mono text-xs text-[#9FB0C3]">
							Total: {formatBytes(snapshot.network.bytes_recv)}
						</div>
					</div>
					<div class="rounded border border-[#263244] bg-[#0B0F14] p-3">
						<div class="text-xs text-[#9FB0C3]">Transmit Rate (TX)</div>
						<div class="mt-1 font-mono text-lg font-semibold text-[#10B981]">
							{formatRate(snapshot.network.tx_bytes_per_sec)}
						</div>
						<div class="mt-1 font-mono text-xs text-[#9FB0C3]">
							Total: {formatBytes(snapshot.network.bytes_sent)}
						</div>
					</div>
				</div>
			</section>
		</div>
	{/if}
</AppShell>
