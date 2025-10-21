<div align="center">

# 🔍 AgencyScout

**A powerful Python toolkit for scraping agency listings from public directories and enriching them with founder information**

[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Code style: black](https://img.shields.io/badge/code%20style-black-000000.svg)](https://github.com/psf/black)

[Features](#-features) • [Installation](#-installation) • [Quick Start](#-quick-start) • [Documentation](#-documentation) • [Contributing](#-contributing)

</div>

---

## 📋 Table of Contents

- [Overview](#-overview)
- [Features](#-features)
- [Installation](#-installation)
- [Quick Start](#-quick-start)
- [Documentation](#-documentation)
  - [Finding CSS Selectors](#1-finding-css-selectors)
  - [Scraping Directories](#2-scraping-directories)
  - [Enriching Data](#3-enriching-data)
- [Configuration](#-configuration)
- [Advanced Usage](#-advanced-usage)
- [Project Architecture](#-project-architecture)
- [Troubleshooting](#-troubleshooting)
- [Contributing](#-contributing)
- [License](#-license)

## 🎯 Overview

AgencyScout is a comprehensive web scraping toolkit designed to extract agency listings from public directories (like Clutch, UpCity, DesignRush) and automatically enrich them with founder and leadership information. Built with modern Python technologies, it handles complex scenarios including Cloudflare protection, dynamic content, and anti-bot measures.

### Why AgencyScout?

- **🎨 Generic & Flexible**: Works with any directory site using CSS selectors
- **🛡️ Anti-Bot Resistant**: Built-in Cloudflare bypass and manual navigation modes
- **📊 Data Enrichment**: Automatically extracts founder information from company websites
- **⚡ Modern Stack**: Playwright, httpx, and async Python for performance
- **🎮 Interactive**: Visual browser mode for selector discovery and CAPTCHA solving
- **📝 Configurable**: Central YAML configuration for all settings

## ✨ Features

### Core Capabilities

- **🔧 Generic Scraper**: Scrape any public directory using CSS selectors
- **🎯 Interactive Selector Finder**: Visual tool to discover and test CSS selectors
- **👔 Founder Extraction**: Automatically extracts leadership information (Founders, CEOs, Directors)
- **🤖 Cloudflare Bypass**: Built-in support for bypassing Cloudflare protection
- **🖱️ Manual Navigation Mode**: Human-assisted navigation for complex anti-bot scenarios
- **⚙️ Highly Configurable**: All settings managed via `config.yaml`

### Technical Features

- **Rate Limiting**: Configurable per-site rate limits to respect server resources
- **Robots.txt Compliance**: Optional respect for robots.txt directives
- **Async Architecture**: Efficient concurrent processing
- **Error Handling**: Comprehensive logging and error recovery
- **Multiple Output Formats**: JSON Lines and CSV support
- **Browser Automation**: Playwright and Selenium support

## 📦 Installation

### Prerequisites

- Python 3.11 or higher
- Google Chrome (for Cloudflare bypass feature)
- Git

### Step-by-Step Installation

1. **Clone the repository:**
   ```bash
   git clone https://github.com/rrajanuk/AgencyScout.git
   cd AgencyScout
   ```

2. **Create a virtual environment (recommended):**
   ```bash
   python -m venv venv
   
   # On Windows
   venv\Scripts\activate
   
   # On macOS/Linux
   source venv/bin/activate
   ```

3. **Install dependencies:**
   ```bash
   pip install -e .
   ```

4. **Install Playwright browsers:**
   ```bash
   python -m playwright install
   ```

5. **Verify installation:**
   ```bash
   python -m agentscout.main --help
   ```

### Optional: Development Tools

For development work, install additional tools:
```bash
pip install -e ".[dev]"
```

This includes:
- `pytest` - Testing framework
- `black` - Code formatter
- `isort` - Import sorter
- `mypy` - Static type checker

## 🚀 Quick Start

Get started with AgencyScout in three simple steps:

### 1. Find CSS Selectors (First Time Setup)

```bash
python -m agentscout.tools.selector_finder "https://clutch.co/directory/agencies"
```

This opens an interactive browser to help you identify the correct CSS selectors. Copy the output to `config.yaml`.

### 2. Scrape Directory

```bash
python -m agentscout.main step1 generic-scrape \
  --url "https://clutch.co/directory/agencies" \
  --site-name "clutch" \
  --limit 10
```

### 3. Enrich with Founder Data

```bash
python -m agentscout.main step2 enrich \
  --input output/clutch_companies.jsonl \
  --out output/clutch_founders.csv
```

That's it! You now have a CSV file with agency listings enriched with founder information.

---

## 📖 Documentation

### 1. Finding CSS Selectors

Before scraping a new directory site, you need to identify the CSS selectors for extracting data.

#### Using the Interactive Selector Finder

```bash
python -m agentscout.tools.selector_finder "https://clutch.co/directory/agencies"
```

**The tool will help you identify:**
- **Container**: The element that wraps each listing
- **Fields**: Selectors for company name, website, location, etc.
- **Pagination**: The "Next Page" button or link

**Example Output:**
```yaml
selectors:
  clutch:
    container: 'div.provider.provider-row'
    fields:
      company_name: 'h3.provider__title > a.provider__title-link'
      website: '.website-link__item[href]'
      location: '.provider__highlights-item.location'
    pagination: '.sg-pagination-v2-next[href]'
```

Copy this configuration into `agentscout/config.yaml` under the `selectors` section.

### 2. Scraping Directories

Once selectors are configured, you can scrape the directory.

#### Basic Scraping

```bash
python -m agentscout.main step1 generic-scrape \
  --url "https://clutch.co/directory/agencies" \
  --site-name "clutch" \
  --limit 10
```

#### Command Options

| Option | Description | Default |
|--------|-------------|---------|
| `--url` | Starting URL for the directory | Required* |
| `--site-name` | Name/key in config.yaml | `generic` |
| `--limit` | Maximum number of pages to scrape | None (all pages) |
| `--output-dir` | Output directory path | `output` |
| `--headless` | Run browser in headless mode | `false` |
| `--rate-limit` | Seconds between requests | `2.0` |
| `--interactive` | Allow manual intervention | `true` |
| `--bypass-cloudflare` | Enable Cloudflare bypass | `false` |
| `--manual-navigation` | Enable manual pagination | `false` |

*Not required when using `--manual-navigation`

#### Cloudflare Bypass Mode

For sites protected by Cloudflare:

```bash
python -m agentscout.main step1 generic-scrape \
  --url "https://example.com/directory" \
  --site-name "example" \
  --bypass-cloudflare \
  --user-data-dir "C:\Users\YourName\AppData\Local\Google\Chrome\User Data\Profile 1" \
  --chrome-executable-path "C:\Program Files\Google\Chrome\Application\chrome.exe"
```

**Features:**
- Uses `undetected-chromedriver` to avoid detection
- Applies `selenium-stealth` for human-like behavior
- Supports persistent Chrome profiles
- Adds random delays between actions
- Detects and waits for challenge resolution

#### Manual Navigation Mode

For sites with aggressive anti-bot measures:

```bash
python -m agentscout.main step1 generic-scrape \
  --site-name "clutch" \
  --bypass-cloudflare \
  --manual-navigation
```

**Workflow:**
1. Browser opens (no automatic navigation)
2. Manually navigate to the target page
3. Solve any CAPTCHAs or challenges
4. Press Enter to scrape current page
5. Manually navigate to next page
6. Repeat or type `stop` to finish

**Best for:**
- Sites with complex Cloudflare challenges
- CAPTCHA-protected directories
- Login-required pages
- Sites that detect automated pagination

### 3. Enriching Data

Extract founder information from scraped companies:

```bash
python -m agentscout.main step2 enrich \
  --input output/clutch_companies.jsonl \
  --out output/clutch_founders.csv \
  --first-only
```

#### Command Options

| Option | Description | Default |
|--------|-------------|---------|
| `--input` | Input file (JSONL or CSV) | Required |
| `--out` | Output CSV file path | `output/founders_enriched.csv` |
| `--max-pages` | Max pages to visit per domain | `15` |
| `--rate-limit` | Seconds between requests | `2.0` |
| `--headless` | Run browser in headless mode | `true` |
| `--first-only` | Return only first founder found | `false` |
| `--concurrency` | Concurrent requests | `5` |

**The enrichment process:**
1. Visits each company's website
2. Looks for team/about/leadership pages
3. Extracts names with matching titles (Founder, CEO, Director, etc.)
4. Uses JSON-LD structured data when available
5. Returns confidence scores for each match

## ⚙️ Configuration

All settings are managed in `agentscout/config.yaml`:

### Browser Settings
```yaml
browser:
  headless: true
  slow_mo: 50  # milliseconds delay
  timeout: 30000  # milliseconds
  user_agent_rotation: true
```

### Rate Limiting
```yaml
rate_limits:
  default: 2.0  # seconds
  clutch: 2.0
  upcity: 2.0
```

### Selectors
```yaml
selectors:
  clutch:
    container: 'div.provider.provider-row'
    fields:
      company_name: 'h3.provider__title > a'
      website: '.website-link__item[href]'
      location: '.provider__highlights-item.location'
    pagination: '.sg-pagination-v2-next[href]'
```

### Founder Detection
```yaml
founder_detection:
  title_regex: '\b(Founder|Co[-\s]?Founder|CEO|Owner|Managing\sDirector|Principal|Partner|Director|President)\b'
  confidence_thresholds:
    json_ld_founder: 0.95
    team_page_title_match: 0.85
    about_page_title_match: 0.7
```

## 🔥 Advanced Usage

### Custom User Agent Rotation

Edit `config.yaml` to enable user agent rotation:
```yaml
browser:
  user_agent_rotation: true
```

### Persistent Browser Sessions

Use Chrome profiles for authenticated sessions:
```bash
python -m agentscout.main step1 generic-scrape \
  --bypass-cloudflare \
  --user-data-dir "C:\Users\YourName\AppData\Local\Google\Chrome\User Data\Profile 1"
```

### Filtering Results

Configure filters in `config.yaml`:
```yaml
filters:
  countries:
    - United States
    - United Kingdom
    - Canada
  categories:
    - Marketing
    - SEO
    - Web Development
```

### Custom Output Paths

```bash
python -m agentscout.main step1 generic-scrape \
  --output-dir custom_output \
  --site-name mysite
# Outputs to: custom_output/mysite_companies.jsonl
```

## 🏗️ Project Architecture

```
AgencyScout/
├── agentscout/
│   ├── adapters/          # Scraper implementations
│   │   ├── generic_scraper.py
│   │   └── cloudflare_scraper.py
│   ├── core/              # Core utilities
│   │   ├── browser.py     # Playwright browser management
│   │   ├── cloudflare_browser.py  # Selenium + undetected-chrome
│   │   ├── fetch.py       # HTTP request handling
│   │   ├── parse.py       # HTML parsing
│   │   └── titles.py      # Title extraction logic
│   ├── enrich/            # Data enrichment
│   │   └── founder_finder.py
│   ├── pipelines/         # High-level workflows
│   │   ├── generic_scraper.py
│   │   ├── cloudflare_scraper.py
│   │   └── step2_domain_to_founders.py
│   ├── tools/             # CLI tools
│   │   └── selector_finder.py
│   ├── config.yaml        # Central configuration
│   └── main.py            # CLI entry point
├── output/                # Scraped data (generated)
├── logs/                  # Application logs (generated)
├── tests/                 # Test suite
├── pyproject.toml         # Project metadata & dependencies
└── README.md
```

### Key Components

- **`adapters/`**: Low-level scraping logic for different scenarios
- **`core/`**: Reusable utilities (browser, fetch, parse)
- **`enrich/`**: Founder/leadership extraction algorithms
- **`pipelines/`**: Orchestrates end-to-end workflows
- **`tools/`**: Interactive utilities for setup and debugging

## 🔧 Troubleshooting

### Common Issues

#### "Playwright browsers not installed"
```bash
python -m playwright install
```

#### "Chrome not found" (Cloudflare bypass)
Specify Chrome path explicitly:
```bash
--chrome-executable-path "C:\Program Files\Google\Chrome\Application\chrome.exe"
```

#### "Rate limit exceeded"
Increase rate limit in command or `config.yaml`:
```bash
--rate-limit 5.0  # 5 seconds between requests
```

#### "Selectors not working"
1. Re-run the selector finder tool
2. Check if the site structure changed
3. Try viewing the page source manually
4. Enable interactive mode: `--interactive`

#### "Cloudflare still blocking"
1. Use manual navigation mode: `--manual-navigation`
2. Use a persistent Chrome profile: `--user-data-dir`
3. Manually solve the challenge in interactive mode
4. Check if your IP is rate-limited

### Debug Mode

Enable verbose logging:
```bash
# Check logs/agentscout.log for detailed information
# Check logs/errors.jsonl for error traces
```

### Getting Help

- **Issues**: [GitHub Issues](https://github.com/rrajanuk/AgencyScout/issues)
- **Discussions**: [GitHub Discussions](https://github.com/rrajanuk/AgencyScout/discussions)

## 🤝 Contributing

Contributions are welcome! Here's how you can help:

### Development Setup

1. Fork the repository
2. Clone your fork:
   ```bash
   git clone https://github.com/yourusername/AgencyScout.git
   cd AgencyScout
   ```

3. Create a virtual environment:
   ```bash
   python -m venv venv
   source venv/bin/activate  # or venv\Scripts\activate on Windows
   ```

4. Install development dependencies:
   ```bash
   pip install -e ".[dev]"
   ```

5. Run tests:
   ```bash
   pytest
   ```

### Code Style

This project uses:
- **Black** for code formatting (line length: 100)
- **isort** for import sorting
- **mypy** for type checking

Format your code before committing:
```bash
black agentscout/
isort agentscout/
mypy agentscout/
```

### Pull Request Process

1. Create a feature branch: `git checkout -b feature/amazing-feature`
2. Make your changes
3. Add tests if applicable
4. Run tests and linting
5. Commit: `git commit -m 'Add amazing feature'`
6. Push: `git push origin feature/amazing-feature`
7. Open a Pull Request

### Adding New Directory Sites

To add support for a new directory site:

1. Use the selector finder tool to get CSS selectors
2. Add selectors to `config.yaml`
3. Test with a small `--limit` first
4. Document any special requirements
5. Submit a PR with the configuration

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 🙏 Acknowledgments

Built with:
- [Playwright](https://playwright.dev/) - Browser automation
- [httpx](https://www.python-httpx.org/) - HTTP client
- [BeautifulSoup4](https://www.crummy.com/software/BeautifulSoup/) - HTML parsing
- [Typer](https://typer.tiangolo.com/) - CLI framework
- [undetected-chromedriver](https://github.com/ultrafunkamsterdam/undetected-chromedriver) - Cloudflare bypass

---

<div align="center">

**[⬆ back to top](#-agencyscout)**

Made with ❤️ by [Robin Rajan](https://github.com/rrajanuk)

</div>
