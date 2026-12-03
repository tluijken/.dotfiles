# Tool allowlists for the unattended mail agents (triage timer, Matrix bot).
# Both read untrusted mail, so each gets only what its job needs; `dontAsk`
# denies everything else.
rec {
  triage = [
    "Skill(baseflow-inbox)"
    "Bash(baseflow-mail folders)"
    "Bash(baseflow-mail list:*)"
    "Bash(baseflow-mail show:*)"
    "Bash(baseflow-mail move:*)"
    "Bash(baseflow-mail answered:*)"
    "Bash(baseflow-mail rules:*)"
    # rule-forward takes the target from the standing rule, never from the agent.
    "Bash(baseflow-mail rule-forward:*)"
    "Bash(baseflow-slack-general)"
    "Bash(baseflow-incident:*)"
    "mcp__claude_ai_Atlassian__getAccessibleAtlassianResources"
    "mcp__claude_ai_Atlassian__searchJiraIssuesUsingJql"
    "mcp__claude_ai_Atlassian__getJiraIssue"
    "mcp__claude_ai_Atlassian__lookupJiraAccountId"
    "mcp__claude_ai_Atlassian__getJiraProjectIssueTypesMetadata"
    "mcp__claude_ai_Atlassian__createJiraIssue"
    "mcp__claude_ai_Atlassian__addCommentToJiraIssue"
    "mcp__claude_ai_Google_Calendar__search_events"
    "mcp__claude_ai_Google_Calendar__list_events"
    "mcp__claude_ai_Google_Calendar__get_event"
  ];

  # Thomas talks to the bot himself, so it may also write drafts and send one
  # he has seen; free `send` and `forward` stay out.
  bot = triage ++ [
    "Bash(baseflow-mail draft:*)"
    "Bash(baseflow-mail compose:*)"
    "Bash(baseflow-mail show-draft:*)"
    "Bash(baseflow-mail send-draft:*)"
    "Bash(baseflow-mail discard-draft:*)"
    "Bash(baseflow-mail forward-draft:*)"
    "Bash(baseflow-mail contacts:*)"
  ];
}
