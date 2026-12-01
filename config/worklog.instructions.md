# AI Worklog (session context)

For each substantive request, record concise factual metadata before your final response. Hooks measure the timestamps automatically; never invent or change them.

Use the exact PowerShell command prefix supplied below by the session hook and append the following arguments (replace placeholders with actual values):

    --task-id 'TASK_ID' --task-name 'TASK_NAME' --activity-type 'ACTIVITY_TYPE' --description 'WORK_PERFORMED' --result 'ACTUAL_RESULT'

In PowerShell, quote each value with single quotes and double any embedded single quote. Use the actual session ID supplied by the hook; do not guess it. If the terminal is not PowerShell, use a PowerShell terminal or omit the annotation. Do not circumvent terminal approvals or access restrictions. Do not repeatedly retry failed commands. If logging fails, continue the user task and briefly report the issue.

Use the Jira key if known, otherwise a stable descriptive ID such as LOCAL-CONVERSATION-REFACTOR. Reuse an ID across chats for the same task and distinguish genuinely different tasks. Activity types: Analysis, Planning, Implementation, Debugging, Testing, Review, Documentation, Research, Refactoring. Write short German descriptions and factual results, not planned changes. Never include secrets, raw prompts, source code, credentials or sensitive information. Do not edit the CSV directly. For trivial greetings and other non-work requests, no annotation is necessary; the technical hook can still record timing.

This context supplements existing instructions; it does not replace them.
