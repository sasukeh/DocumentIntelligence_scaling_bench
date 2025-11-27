#!/usr/bin/env python3
"""
Setup environment variables for Document Intelligence testing.
Cross-platform Python version of the setup script.
"""

import os
import sys
import subprocess
from pathlib import Path
from typing import Optional, Tuple

try:
    from rich.console import Console
    from rich.prompt import Prompt, Confirm
    from rich.panel import Panel
    HAS_RICH = True
except ImportError:
    HAS_RICH = False


class EnvSetup:
    """Environment setup helper class."""
    
    def __init__(self):
        self.script_dir = Path(__file__).parent
        self.project_root = self.script_dir.parent
        self.env_file = self.project_root / ".env"
        
        if HAS_RICH:
            self.console = Console()
        else:
            self.console = None
            
    def print_header(self, text: str):
        """Print a header."""
        if self.console:
            self.console.print(Panel(f"[bold blue]{text}[/bold blue]"))
        else:
            print("=" * 50)
            print(text)
            print("=" * 50)
            
    def print_success(self, text: str):
        """Print success message."""
        if self.console:
            self.console.print(f"[green]✓ {text}[/green]")
        else:
            print(f"✓ {text}")
            
    def print_warning(self, text: str):
        """Print warning message."""
        if self.console:
            self.console.print(f"[yellow]⚠ {text}[/yellow]")
        else:
            print(f"⚠ {text}")
            
    def print_error(self, text: str):
        """Print error message."""
        if self.console:
            self.console.print(f"[red]✗ {text}[/red]")
        else:
            print(f"✗ {text}")
            
    def prompt(self, message: str, default: str = "", password: bool = False) -> str:
        """Prompt for input."""
        if self.console and HAS_RICH:
            return Prompt.ask(message, default=default, password=password)
        else:
            if password:
                import getpass
                return getpass.getpass(f"{message}: ")
            else:
                result = input(f"{message} [{default}]: " if default else f"{message}: ")
                return result or default
                
    def confirm(self, message: str, default: bool = False) -> bool:
        """Confirm action."""
        if self.console and HAS_RICH:
            return Confirm.ask(message, default=default)
        else:
            result = input(f"{message} [{'Y/n' if default else 'y/N'}]: ").strip().lower()
            if not result:
                return default
            return result in ('y', 'yes')
            
    def check_existing_env(self) -> bool:
        """Check if .env already exists."""
        if self.env_file.exists():
            self.print_warning(".env file already exists")
            print("\nCurrent contents (keys hidden):")
            print("-" * 40)
            with open(self.env_file) as f:
                for line in f:
                    if "KEY" in line and "=" in line:
                        key, _ = line.split("=", 1)
                        print(f"{key}=********")
                    else:
                        print(line.rstrip())
            print("-" * 40)
            
            return self.confirm("\nDo you want to overwrite it?", default=False)
        return True
        
    def try_azure_cli(self) -> Tuple[Optional[str], Optional[str]]:
        """Try to get configuration from Azure CLI."""
        try:
            # Check if az is available
            subprocess.run(["az", "--version"], capture_output=True, check=True)
        except (subprocess.CalledProcessError, FileNotFoundError):
            return None, None
            
        if not self.confirm("Do you have an existing Document Intelligence resource in Azure?"):
            return None, None
            
        resource_name = self.prompt("Enter the resource name")
        resource_group = self.prompt("Enter the resource group")
        
        if not resource_name or not resource_group:
            return None, None
            
        print("Fetching configuration from Azure...")
        
        try:
            # Get endpoint
            result = subprocess.run(
                ["az", "cognitiveservices", "account", "show",
                 "--name", resource_name,
                 "--resource-group", resource_group,
                 "--query", "properties.endpoint",
                 "--output", "tsv"],
                capture_output=True, text=True, check=True
            )
            endpoint = result.stdout.strip()
            
            # Get key
            result = subprocess.run(
                ["az", "cognitiveservices", "account", "keys", "list",
                 "--name", resource_name,
                 "--resource-group", resource_group,
                 "--query", "key1",
                 "--output", "tsv"],
                capture_output=True, text=True, check=True
            )
            key = result.stdout.strip()
            
            if endpoint and key:
                self.print_success("Configuration retrieved from Azure")
                return endpoint, key
                
        except subprocess.CalledProcessError as e:
            self.print_warning(f"Could not retrieve configuration: {e}")
            
        return None, None
        
    def get_manual_config(self) -> Tuple[str, str]:
        """Get configuration manually."""
        print("\nYou can find these values in the Azure Portal:")
        print("  1. Go to your Document Intelligence resource")
        print("  2. Click 'Keys and Endpoint' in the left menu\n")
        
        endpoint = self.prompt(
            "Enter Document Intelligence Endpoint\n"
            "(e.g., https://your-resource-name.cognitiveservices.azure.com/)"
        )
        
        if not endpoint:
            self.print_error("Endpoint is required")
            sys.exit(1)
            
        # Ensure endpoint ends with /
        if not endpoint.endswith("/"):
            endpoint = endpoint + "/"
            
        key = self.prompt("Enter Document Intelligence API Key", password=True)
        
        if not key:
            self.print_error("API Key is required")
            sys.exit(1)
            
        return endpoint, key
        
    def validate_config(self, endpoint: str, key: str) -> bool:
        """Validate the configuration."""
        self.print_header("Validating Configuration")
        
        print("Testing connection to Document Intelligence...")
        
        try:
            import urllib.request
            import urllib.error
            
            url = f"{endpoint}documentintelligence/info?api-version=2024-02-29-preview"
            req = urllib.request.Request(url)
            req.add_header("Ocp-Apim-Subscription-Key", key)
            
            try:
                with urllib.request.urlopen(req, timeout=10) as response:
                    if response.status == 200:
                        self.print_success("Connection successful!")
                        return True
            except urllib.error.HTTPError as e:
                if e.code == 401:
                    self.print_error("Authentication failed - check your API key")
                elif e.code == 404:
                    self.print_warning("Endpoint returned 404 - this might be normal")
                    return True
                else:
                    self.print_warning(f"HTTP Error: {e.code}")
            except urllib.error.URLError as e:
                self.print_warning(f"Could not connect: {e.reason}")
                
        except Exception as e:
            self.print_warning(f"Validation error: {e}")
            
        return self.confirm("Continue anyway?", default=False)
        
    def create_env_file(self, endpoint: str, key: str):
        """Create the .env file."""
        self.print_header("Creating .env file")
        
        from datetime import datetime
        
        content = f"""# Azure Document Intelligence Configuration
# Created by setup_env.py on {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

DI_ENDPOINT={endpoint}
DI_KEY={key}

# Optional: Custom model ID (leave empty for prebuilt models)
# DI_MODEL_ID=your-custom-model-id
"""
        
        with open(self.env_file, "w") as f:
            f.write(content)
            
        # Set file permissions (Unix only)
        try:
            os.chmod(self.env_file, 0o600)
            self.print_success("File permissions set to 600 (owner read/write only)")
        except Exception:
            pass  # Windows doesn't support chmod
            
        self.print_success(f".env file created at: {self.env_file}")
        
    def show_next_steps(self):
        """Show next steps."""
        self.print_header("Setup Complete!")
        
        print("""
Your environment is now configured.

Next steps:
  1. Activate virtual environment:
     source .venv/bin/activate  # macOS/Linux
     .venv\\Scripts\\activate     # Windows

  2. Run the connection test:
     python quick_test.py

  3. Run the load test:
     python load_test.py --tps 60 --duration 300
""")

    def run(self):
        """Run the setup process."""
        self.print_header("Document Intelligence Environment Setup")
        
        os.chdir(self.project_root)
        
        if not self.check_existing_env():
            print("Keeping existing .env file.")
            return
            
        # Try Azure CLI first
        endpoint, key = self.try_azure_cli()
        
        # Fall back to manual entry
        if not endpoint or not key:
            endpoint, key = self.get_manual_config()
            
        # Validate
        if not self.validate_config(endpoint, key):
            sys.exit(1)
            
        # Create file
        self.create_env_file(endpoint, key)
        
        # Show next steps
        self.show_next_steps()


def main():
    setup = EnvSetup()
    setup.run()


if __name__ == "__main__":
    main()
