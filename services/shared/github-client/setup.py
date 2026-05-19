"""Setup script for github-client shared library."""

from setuptools import find_packages, setup

setup(
    name="github-client",
    version="1.0.0",
    description="Shared library for GitHub MCP integration in IA-Factory",
    author="IA-Factory Team",
    packages=find_packages(),
    python_requires=">=3.11",
    install_requires=[
        "httpx>=0.24.0",
    ],
)

