<script lang="ts">
	interface Props {
		kind: 'loading' | 'empty' | 'error';
		title: string;
		message: string;
		actionLabel?: string;
		onAction?: () => void;
	}

	let { kind, title, message, actionLabel, onAction }: Props = $props();
</script>

<div
	class="rounded-md border p-6 text-sm {kind === 'error'
		? 'border-[#EF4444]/50 bg-[#EF4444]/10 text-[#FCA5A5]'
		: 'border-[#263244] bg-[#121821] text-[#9FB0C3]'}"
	role={kind === 'error' ? 'alert' : 'status'}
>
	<p class="font-semibold text-[#E6EDF3] mb-1">{title}</p>
	<p>{message}</p>
	{#if actionLabel && onAction}
		<button
			type="button"
			onclick={onAction}
			class="mt-4 inline-flex min-h-11 items-center rounded border border-[#263244] bg-[#192230] px-4 py-2 text-sm font-medium text-[#E6EDF3] hover:border-[#22D3EE]"
		>
			{actionLabel}
		</button>
	{/if}
</div>
