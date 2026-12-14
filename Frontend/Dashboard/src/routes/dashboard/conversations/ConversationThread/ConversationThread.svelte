<script lang="ts">
    import type {PageData} from "../$types"
    import {ChatBubble} from "@voice-agent/ui"

    let {messages}: {
        messages: PageData["messages"]
    } = $props()
</script>

<main class="grid grid-cols-1 content-start gap-6 p-4">
    {#each messages as message (message.id)}
        <ChatBubble isAiGenerated={message.role === "assistant"} text={message.text}></ChatBubble>
    {/each}
</main>