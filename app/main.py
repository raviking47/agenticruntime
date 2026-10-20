import logging
import os
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI

from app.agents.llm import get_model
from app.agents.register import register_agents
from app.capability_registry import CapabilityRegistry
from app.engine.agent_creator import AgentCreator
from app.engine.runtime import AgentRuntime
from app.engine.template_create_engine import TemplateCreateEngine
from app.engine.workflow import WorkflowEngine
from app.routes.agent import router as agent_router
from app.routes.runtime import create_router as create_runtime_router
from app.tools.tool_registry import ToolRegistry
from app.registry_instance import agent_registry, registry_catalog, runtime_store
from app.templates.builtin_tools import (
    git_diff,
    git_change_summary,
    git_commit,
    git_last_commit,
    git_log,
    git_stage,
    git_status,
    list_files,
    read_file,
    web_search,
    write_file,
)
from app.templates.tool_template import ToolTemplate

load_dotenv(Path(__file__).with_name(".env"))

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO").upper(),
    format="%(asctime)s %(levelname)s %(name)s - %(message)s",
)

app = FastAPI(title="Dynamic Agent Engine")
capability_registry = CapabilityRegistry()

# LLM shared by the planner and task agents.
llm = get_model()

# Register available tools.
tool_registry = ToolRegistry(registry_catalog, runtime_store)
tool_registry.register(
    read_file,
    capabilities=["file.read"],
    template="file_read",
)
tool_registry.register(
    write_file,
    capabilities=["file.write"],
    template="file_write",
)
tool_registry.register(
    list_files,
    capabilities=["file.list"],
    template="list_files",
)
for git_tool, capability in (
    (git_status, "git.status"),
    (git_log, "git.log"),
    (git_last_commit, "git.last_commit"),
    (git_diff, "git.diff"),
    (git_change_summary, "git.change_summary"),
    (git_stage, "git.add"),
    (git_commit, "git.commit"),
):
    tool_registry.register(git_tool, capabilities=[capability], template=git_tool.name)

# There are no predefined agents; the workflow creates and restores agents.
register_agents()

# Construct the engine.
creator = AgentCreator(
    model=llm,
    tool_registry=tool_registry,
    capability_registry=capability_registry,
)

template_engine = TemplateCreateEngine(llm, tool_registry, agent_registry, runtime_store)
for template in (
    ToolTemplate(
        name="read_file",
        description="Read a UTF-8 text file from the workspace.",
        capabilities=["file.read"],
        function=read_file,
    ),
    ToolTemplate(
        name="write_file",
        description="Write text content to a file in the workspace.",
        capabilities=["file.write"],
        function=write_file,
    ),
    ToolTemplate(
        name="web_search",
        description="Search the public web and return relevant results.",
        capabilities=["web.search"],
        function=web_search,
    ),
    ToolTemplate(
        name="list_files",
        description="List files in a repository directory.",
        capabilities=["file.list"],
        function=list_files,
    ),
    ToolTemplate(name="git_status", description="Read Git working-tree status.", capabilities=["git.status"], function=git_status),
    ToolTemplate(name="git_log", description="Read recent Git commits.", capabilities=["git.log"], function=git_log),
    ToolTemplate(name="git_last_commit", description="Read the latest Git commit.", capabilities=["git.last_commit"], function=git_last_commit),
    ToolTemplate(name="git_diff", description="Read unstaged Git changes.", capabilities=["git.diff"], function=git_diff),
    ToolTemplate(name="git_change_summary", description="Summarize Git changes without modifying the repository.", capabilities=["git.change_summary"], function=git_change_summary),
    ToolTemplate(name="git_stage", description="Stage explicit Git paths without pushing.", capabilities=["git.add"], function=git_stage),
    ToolTemplate(name="git_commit", description="Create a local Git commit from staged changes without pushing.", capabilities=["git.commit"], function=git_commit),
):
    template_engine.register_tool_template(template)
template_engine.restore_tools()
template_engine.restore_agents()
workflow = WorkflowEngine(creator, template_engine)
runtime = AgentRuntime(workflow)

app.include_router(create_runtime_router(
    tool_registry=tool_registry,
    runtime=runtime,
    agent_registry=agent_registry,
    registry_catalog=registry_catalog,
    capability_registry=capability_registry,
))
app.include_router(agent_router)
