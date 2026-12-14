<script lang="ts">
	export interface HistorySample {
		timestamp: string;
		cpu_percent: number;
		memory_percent: number;
		rx_bytes_per_sec: number;
		tx_bytes_per_sec: number;
	}

	let { samples }: { samples: HistorySample[] } = $props();

	const width = 640;
	const height = 200;
	const padLeft = 38;
	const padRight = 14;
	const padTop = 14;
	const padBottom = 24;

	function toPath(values: number[]): string {
		if (values.length === 0) return '';
		const plotW = width - padLeft - padRight;
		const plotH = height - padTop - padBottom;
		const step = values.length > 1 ? plotW / (values.length - 1) : plotW;
		return values
			.map((val, idx) => {
				const clamped = Math.max(0, Math.min(100, val));
				const x = padLeft + idx * step;
				const y = padTop + plotH * (1 - clamped / 100);
				return `${idx === 0 ? 'M' : 'L'}${x.toFixed(1)},${y.toFixed(1)}`;
			})
			.join(' ');
	}

	const cpuPath = $derived(toPath(samples.map((s) => s.cpu_percent)));
	const memPath = $derived(toPath(samples.map((s) => s.memory_percent)));
</script>

<div class="w-full overflow-hidden">
	<svg
		viewBox="0 0 {width} {height}"
		class="w-full h-48 sm:h-56"
		role="img"
		aria-label="Line chart of CPU and memory utilization over recent samples"
	>
		{#each [0, 25, 50, 75, 100] as tick}
			{@const y = padTop + (height - padTop - padBottom) * (1 - tick / 100)}
			<line x1={padLeft} y1={y} x2={width - padRight} y2={y} stroke="#263244" stroke-width="1" />
			<text x={padLeft - 8} y={y + 4} text-anchor="end" fill="#9FB0C3" font-size="11" font-family="monospace">
				{tick}%
			</text>
		{/each}

		{#if cpuPath}
			<path d={cpuPath} fill="none" stroke="#22D3EE" stroke-width="2.2" stroke-linejoin="round" />
		{/if}
		{#if memPath}
			<path d={memPath} fill="none" stroke="#10B981" stroke-width="2.2" stroke-linejoin="round" stroke-dasharray="5 3" />
		{/if}
	</svg>
	<div class="mt-2 flex flex-wrap items-center gap-5 text-xs text-[#9FB0C3]">
		<span class="inline-flex items-center gap-2">
			<span class="inline-block h-0.5 w-5 bg-[#22D3EE]" aria-hidden="true"></span>
			<span>CPU % (solid)</span>
		</span>
		<span class="inline-flex items-center gap-2">
			<span class="inline-block h-0.5 w-5 border-t-2 border-dashed border-[#10B981]" aria-hidden="true"></span>
			<span>Memory % (dashed)</span>
		</span>
		<span class="font-mono ml-auto">{samples.length} samples</span>
	</div>
</div>
