#!/usr/bin/env python3
"""Test script to create and delete a project via API."""

import asyncio
import httpx
import sys
from datetime import datetime
import json

async def create_project(project_name: str):
    """Create a new project via storage-service API."""
    print(f"\n📝 Creating project: {project_name}")
    
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                "http://localhost:8206/v1/projects",
                json={
                    "name": project_name,
                    "description": f"Test project created at {datetime.now().isoformat()}"
                }
            )
            
            print(f"📊 Status: {response.status_code}")
            
            if response.status_code in [200, 201]:
                result = response.json()
                project_id = result.get("id")
                jira_key = result.get("jira_project_key")
                confluence_key = result.get("confluence_space_key")
                print(f"✅ Project created!")
                print(f"   ID: {project_id}")
                print(f"   Jira Key: {jira_key}")
                print(f"   Confluence Space: {confluence_key}")
                return {
                    "id": project_id,
                    "jira_key": jira_key,
                    "confluence_key": confluence_key
                }
            else:
                print(f"❌ Failed: {response.text[:200]}")
                return None
    except Exception as e:
        print(f"❌ Error: {str(e)}")
        return None


async def delete_project(project_id: str):
    """Delete a project via storage-service API."""
    print(f"\n🗑️  Deleting project: {project_id}")
    
    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.delete(
                f"http://localhost:8206/v1/projects/{project_id}"
            )
            
            print(f"📊 Status: {response.status_code}")
            print(f"📄 Response: {response.text[:500]}")
            
            if response.status_code == 200:
                result = response.json()
                print(f"✅ Delete endpoint returned success!")
                
                # Check deletion summary
                if "deletion_summary" in result:
                    summary = result["deletion_summary"]
                    print(f"\n📋 Deletion Summary:")
                    print(f"   Database: {'✅' if summary.get('database') else '❌'}")
                    print(f"   Jira: {'✅' if summary.get('jira') else '❌'}")
                    print(f"   Confluence: {'✅' if summary.get('confluence') else '❌'}")
                    print(f"   GitHub: {'✅' if summary.get('github') else '❌'}")
                    print(f"   MinIO: {'✅' if summary.get('minio') else '❌'}")
                    print(f"   Qdrant: {'✅' if summary.get('qdrant') else '❌'}")
                    return summary
                return result
            else:
                print(f"❌ Delete failed with status {response.status_code}")
                return None
    except Exception as e:
        print(f"❌ Error: {str(e)}")
        return None


async def main():
    """Main test flow."""
    print("=" * 60)
    print("🧪 PROJECT CREATION & DELETION TEST")
    print("=" * 60)
    
    # Create a test project
    project_name = f"test-delete-{datetime.now().strftime('%H%M%S')}"
    project_info = await create_project(project_name)
    
    if not project_info:
        print("\n❌ Failed to create project, aborting test")
        return 1
    
    # Wait a moment for Jira/Confluence to be created
    print("\n⏳ Waiting 3 seconds for Jira/Confluence creation...")
    await asyncio.sleep(3)
    
    # Delete the project
    deletion_result = await delete_project(project_info["id"])
    
    print("\n" + "=" * 60)
    print("✅ TEST COMPLETE")
    print("=" * 60)
    
    if deletion_result and deletion_result.get("database"):
        print("✅ Cascading delete appears to have executed")
        return 0
    else:
        print("❌ Cascading delete may have failed")
        return 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
