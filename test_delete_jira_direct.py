#!/usr/bin/env python3
"""Direct test script to delete Jira project via REST API."""

import asyncio
import httpx
import sys

async def delete_jira_project_direct(project_key: str):
    """Delete a Jira project directly via REST API."""
    
    # Get credentials from environment
    import os
    jira_url = os.getenv("JIRA_URL", "https://iafactoryqa.atlassian.net")
    jira_email = os.getenv("JIRA_EMAIL")
    jira_api_token = os.getenv("JIRA_API_TOKEN")
    
    if not jira_email or not jira_api_token:
        print("❌ Error: JIRA_EMAIL and JIRA_API_TOKEN environment variables not set")
        return False
    
    print(f"🔍 Attempting to delete Jira project: {project_key}")
    print(f"📍 Jira URL: {jira_url}")
    print(f"👤 Email: {jira_email}")
    
    # Build delete URL
    delete_url = f"{jira_url}/rest/api/3/projects/{project_key}"
    print(f"🔗 Delete URL: {delete_url}")
    
    try:
        async with httpx.AsyncClient() as client:
            # Make DELETE request with basic auth
            response = await client.delete(
                delete_url,
                auth=(jira_email, jira_api_token),
                timeout=30.0
            )
            
            print(f"\n📊 Response Status: {response.status_code}")
            print(f"📄 Response Body: {response.text[:500] if response.text else '(empty)'}")
            
            if response.status_code in [200, 202, 204]:
                print(f"✅ Project {project_key} deleted successfully!")
                return True
            elif response.status_code == 401:
                print("❌ Authentication failed (401) - Check JIRA_EMAIL and JIRA_API_TOKEN")
                return False
            elif response.status_code == 403:
                print("❌ Permission denied (403) - User may not have delete permissions")
                return False
            elif response.status_code == 404:
                print("❌ Project not found (404) - Project may have already been deleted")
                return False
            else:
                print(f"❌ Unexpected status code: {response.status_code}")
                return False
                
    except Exception as e:
        print(f"❌ Error: {str(e)}")
        return False


async def delete_confluence_space_direct(space_key: str):
    """Delete a Confluence space directly via REST API."""
    
    # Get credentials from environment
    import os
    confluence_url = os.getenv("CONFLUENCE_URL", "https://iafactoryqa.atlassian.net/wiki")
    jira_email = os.getenv("JIRA_EMAIL")
    jira_api_token = os.getenv("JIRA_API_TOKEN")
    
    if not jira_email or not jira_api_token:
        print("❌ Error: JIRA_EMAIL and JIRA_API_TOKEN environment variables not set")
        return False
    
    print(f"\n🔍 Attempting to delete Confluence space: {space_key}")
    print(f"📍 Confluence URL: {confluence_url}")
    
    # Build delete URL
    delete_url = f"{confluence_url}/rest/api/space/{space_key}"
    print(f"🔗 Delete URL: {delete_url}")
    
    try:
        async with httpx.AsyncClient() as client:
            # Make DELETE request with basic auth
            response = await client.delete(
                delete_url,
                auth=(jira_email, jira_api_token),
                timeout=30.0
            )
            
            print(f"\n📊 Response Status: {response.status_code}")
            print(f"📄 Response Body: {response.text[:500] if response.text else '(empty)'}")
            
            if response.status_code in [200, 202, 204]:
                print(f"✅ Space {space_key} deleted successfully!")
                return True
            elif response.status_code == 401:
                print("❌ Authentication failed (401) - Check JIRA_EMAIL and JIRA_API_TOKEN")
                return False
            elif response.status_code == 403:
                print("❌ Permission denied (403) - User may not have delete permissions")
                return False
            elif response.status_code == 404:
                print("❌ Space not found (404) - Space may have already been deleted")
                return False
            else:
                print(f"❌ Unexpected status code: {response.status_code}")
                return False
                
    except Exception as e:
        print(f"❌ Error: {str(e)}")
        return False


async def main():
    """Main function."""
    project_key = "CD1FCED094"
    
    print("=" * 60)
    print("🧪 DIRECT JIRA & CONFLUENCE DELETION TEST")
    print("=" * 60)
    
    # Test Jira deletion
    jira_result = await delete_jira_project_direct(project_key)
    
    # Test Confluence deletion
    confluence_result = await delete_confluence_space_direct(project_key)
    
    print("\n" + "=" * 60)
    print("📋 RESULTS")
    print("=" * 60)
    print(f"Jira deletion: {'✅ SUCCESS' if jira_result else '❌ FAILED'}")
    print(f"Confluence deletion: {'✅ SUCCESS' if confluence_result else '❌ FAILED'}")
    
    return 0 if (jira_result and confluence_result) else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
