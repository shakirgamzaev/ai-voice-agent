<script lang="ts">
	import { formatDate } from './dateFormatter';
	import StatusIcon from './StatusIcon.svelte';
	type Props = {
		customerUserName: string;
		dateLastMessage: Date;
		latestMessageText: string;
		conversationStatus: 'resolved' | 'unresolved' | 'escalated';
	};
	let props: Props = $props();
</script>

<div class="flex items-center w-full p-4 px-4 gap-2.5 border-b border-[#bfbfbf]">
	<div class="rounded-full bg-[#3a30eed8] p-6"></div>

	<div class="flex flex-col gap-0 grow min-w-0 text-conversation-list-text">
		<div class="flex justify-between items-center">
			<p class="text-[1rem] font-bold text-black">{props.customerUserName}</p>
			<p class="text-sm">{formatDate(props.dateLastMessage)}</p>
		</div>
        <div class="flex gap-1 grow items-center">
            <p class="min-w-0 flex-1 truncate text-[0.8rem]">{props.latestMessageText}</p>
            <div class="shrink-0">
                <StatusIcon conversationStatus={props.conversationStatus} iconSize={14}></StatusIcon>
            </div>
        </div>
	</div>
</div>
