#!/usr/bin/env python3
"""
Check available issue types in Jira project.
"""
import asyncio
import os
import httpx
from dotenv import load_dotenv
from rich.console import Console
from rich.table import Table
from rich import print as rprint

# Load environment variables
load_dotenv()

JIRA_URL = os.getenv("JIRA_URL")
USERNAME = os.getenv("ATLASSIAN_USERNAME")
API_TOKEN = os.getenv("ATLASSIAN_API_TOKEN")

console = Console()


async def get_project_issue_types():
    """Get all issue types available in the project."""

    auth = (USERNAME, API_TOKEN)

    async with httpx.AsyncClient(timeout=30.0) as client:
        # Get project details including issue types
        response = await client.get(
            f"{JIRA_URL}/rest/api/3/project/KAN",
            auth=auth
        )
        response.raise_for_status()
        project = response.json()

        console.print(f"\n[bold cyan]Project: {project.get('name')} ({project.get('key')})[/bold cyan]")
        console.print(f"Type: {project.get('projectTypeKey')}")
        console.print(f"Style: {project.get('style')}\n")

        # Get issue types from project
        if 'issueTypes' in project:
            table = Table(title="Available Issue Types")
            table.add_column("ID", style="cyan")
            table.add_column("Name", style="green")
            table.add_column("Description", style="yellow")
            table.add_column("Hierarchy Level", style="magenta")
            table.add_column("Subtask", style="red")

            for issue_type in project['issueTypes']:
                table.add_row(
                    str(issue_type.get('id', '')),
                    issue_type.get('name', ''),
                    issue_type.get('description', '')[:50] if issue_type.get('description') else '',
                    str(issue_type.get('hierarchyLevel', 'N/A')),
                    "✅" if issue_type.get('subtask', False) else "❌"
                )

            console.print(table)

            # Check for Epic and Story specifically
            epic_type = next((t for t in project['issueTypes'] if t['name'].lower() == 'epic'), None)
            story_type = next((t for t in project['issueTypes'] if t['name'].lower() == 'story'), None)
            task_type = next((t for t in project['issueTypes'] if t['name'].lower() == 'task'), None)

            console.print("\n[bold]Issue Type Analysis:[/bold]")
            console.print(f"Epic available: {'✅ Yes (ID: ' + str(epic_type['id']) + ')' if epic_type else '❌ No'}")
            console.print(f"Story available: {'✅ Yes (ID: ' + str(story_type['id']) + ')' if story_type else '❌ No'}")
            console.print(f"Task available: {'✅ Yes (ID: ' + str(task_type['id']) + ')' if task_type else '❌ No'}")

            return project['issueTypes']

        # Fallback: use createmeta API
        console.print("[yellow]No issue types in project response, trying createmeta...[/yellow]")

        response = await client.get(
            f"{JIRA_URL}/rest/api/3/issue/createmeta",
            params={
                "projectKeys": "KAN",
                "expand": "projects.issuetypes.fields"
            },
            auth=auth
        )
        response.raise_for_status()
        data = response.json()

        if 'projects' in data and len(data['projects']) > 0:
            project_meta = data['projects'][0]
            issue_types = project_meta.get('issuetypes', [])

            table = Table(title="Available Issue Types (from createmeta)")
            table.add_column("ID", style="cyan")
            table.add_column("Name", style="green")
            table.add_column("Description", style="yellow")
            table.add_column("Subtask", style="red")
            table.add_column("Fields Count", style="magenta")

            for issue_type in issue_types:
                fields_count = len(issue_type.get('fields', {}))
                table.add_row(
                    str(issue_type.get('id', '')),
                    issue_type.get('name', ''),
                    issue_type.get('description', '')[:50] if issue_type.get('description') else '',
                    "✅" if issue_type.get('subtask', False) else "❌",
                    str(fields_count)
                )

            console.print(table)

            return issue_types

        console.print("[red]No issue types found![/red]")
        return []


async def get_createmeta_for_type(issue_type_id: str, issue_type_name: str):
    """Get detailed field metadata for a specific issue type."""

    auth = (USERNAME, API_TOKEN)

    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.get(
            f"{JIRA_URL}/rest/api/3/issue/createmeta",
            params={
                "projectKeys": "KAN",
                "issuetypeIds": issue_type_id,
                "expand": "projects.issuetypes.fields"
            },
            auth=auth
        )
        response.raise_for_status()
        data = response.json()

        if 'projects' in data and len(data['projects']) > 0:
            project = data['projects'][0]
            if 'issuetypes' in project and len(project['issuetypes']) > 0:
                issue_type = project['issuetypes'][0]
                fields = issue_type.get('fields', {})

                console.print(f"\n[bold cyan]Fields for {issue_type_name} (ID: {issue_type_id}):[/bold cyan]\n")

                # Required fields
                required_fields = {k: v for k, v in fields.items() if v.get('required', False)}

                if required_fields:
                    table = Table(title=f"Required Fields for {issue_type_name}")
                    table.add_column("Key", style="cyan")
                    table.add_column("Name", style="green")
                    table.add_column("Schema Type", style="yellow")
                    table.add_column("Allowed Values", style="magenta")

                    for key, field in required_fields.items():
                        schema = field.get('schema', {})
                        schema_type = schema.get('type', 'N/A')
                        if 'items' in schema:
                            schema_type += f" of {schema['items']}"

                        allowed = ""
                        if 'allowedValues' in field:
                            values = [v.get('name', str(v)) for v in field['allowedValues'][:3]]
                            allowed = ", ".join(values)
                            if len(field['allowedValues']) > 3:
                                allowed += "..."

                        table.add_row(
                            key,
                            field.get('name', ''),
                            schema_type,
                            allowed
                        )

                    console.print(table)
                else:
                    console.print(f"[yellow]No required fields for {issue_type_name}[/yellow]")

                # All fields summary
                console.print(f"\n[dim]Total fields: {len(fields)}[/dim]")
                console.print(f"[dim]Required fields: {len(required_fields)}[/dim]")
                console.print(f"[dim]Optional fields: {len(fields) - len(required_fields)}[/dim]")


async def main():
    """Main execution."""

    console.print("[bold green]🔍 Analyzing Jira Issue Types[/bold green]\n")

    # Get all issue types
    issue_types = await get_project_issue_types()

    if not issue_types:
        console.print("[red]❌ No issue types found[/red]")
        return

    # Get detailed metadata for Epic and Story if available
    epic = next((t for t in issue_types if t['name'].lower() == 'epic'), None)
    story = next((t for t in issue_types if t['name'].lower() == 'story'), None)
    task = next((t for t in issue_types if t['name'].lower() == 'task'), None)

    if epic:
        await get_createmeta_for_type(str(epic['id']), epic['name'])

    if story:
        await get_createmeta_for_type(str(story['id']), story['name'])

    if task:
        await get_createmeta_for_type(str(task['id']), task['name'])

    # If no Epic or Story, show first available type
    if not epic and not story and issue_types:
        first_type = issue_types[0]
        await get_createmeta_for_type(str(first_type['id']), first_type['name'])


if __name__ == "__main__":
    asyncio.run(main())
