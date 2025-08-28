import requests
from bs4 import BeautifulSoup
import time
import sys
from urllib.parse import urljoin, urlparse
import argparse
import re


def get_search_results(query, page=1):
    base_url = "https://www.detik.com/search/searchall"
    params = {
        "query": query,
        "page": page
    }
    
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.5",
        "Accept-Encoding": "gzip, deflate",
        "Connection": "keep-alive",
    }
    
    try:
        response = requests.get(base_url, params=params, headers=headers, timeout=10)
        response.raise_for_status()  # Raises an HTTPError for bad responses
        return response
    except requests.exceptions.RequestException as e:
        print(f"Error fetching search results: {e}")
        return None


def parse_search_results(html_content):
    try:
        soup = BeautifulSoup(html_content, 'html.parser')
        articles = []
        
        article_items = soup.find_all('article', class_='list-content__item')
        
        for item in article_items:
            try:
                article_data = {}
                
                title_link = item.find('a', class_='media__link')
                if title_link:
                    article_data['title'] = title_link.get('dtr-ttl', 'N/A')
                    article_data['url'] = title_link.get('href', '')
                else:
                    title_link = item.find('a')
                    if title_link:
                        article_data['title'] = title_link.get_text(strip=True) or 'N/A'
                        article_data['url'] = title_link.get('href', '')
                    else:
                        article_data['title'] = 'N/A'
                        article_data['url'] = ''
                
                image = item.find('img')
                if image:
                    article_data['image_link'] = image.get('src', 'N/A')
                else:
                    article_data['image_link'] = 'N/A'
                
                if article_data['url']:
                    articles.append(article_data)
                    
            except Exception as e:
                print(f"Error parsing individual article: {e}")
                continue
                
        return articles
    except Exception as e:
        print(f"Error parsing search results: {e}")
        return []


def get_full_article_content(article_url):
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
            "Accept-Language": "id-ID,id;q=0.9,en-US;q=0.8,en;q=0.7",
            "Connection": "keep-alive",
        }
        
        response = requests.get(article_url, headers=headers, timeout=10)
        response.raise_for_status()
        
        soup = BeautifulSoup(response.content, 'html.parser')
        
        body_selectors = [
            'article.detail__content',
            '.detail__body-text',
            '.read__content',
            '.content-text',
            'div[class*="content"]',
            'div[class*="article"]'
        ]
        
        body_text = "Content not found"
        for selector in body_selectors:
            body_element = soup.select_one(selector)
            if body_element:
                for script in body_element(["script", "style"]):
                    script.decompose()
                text = body_element.get_text(separator=' ', strip=True)
                if text and len(text) > 20:  # Only accept if there's substantial text
                    body_text = text
                    break
        
        clutter_patterns = [
            "SCROLL TO CONTINUE WITH CONTENT",
            "ADVERTISEMENT",
            "Baca juga:",
            "BERITA TERKAIT Selengkapnya",
            "BERITA DETIKCOM LAINNYA",
            "Komentar",
            "Kirim Komentar",
            "Belum ada komentar.",
            "Jadilah yang pertama berkomentar di sini",
            "[Gambas:Twitter]",
            "[Gambas:Video]",
            "Video:",
            "Foto:",
            "(.../...)",
            "Detik Pagi",
            "Detik Sore",
            "Blak-blakan",
            "Main Stage",
            "Program Lainnya"
        ]
        for pattern in clutter_patterns:
            body_text = body_text.replace(pattern, "")
        
        
        body_text = re.sub(r'\([a-z]+/[a-z]+\)', '', body_text)        
        body_text = re.sub(r'[\w\s]+$', '', body_text.rstrip()).strip()
        body_text = " ".join(body_text.split())
        body_text = re.sub(r'Aset Sitaan Kasus[^.]*\.', '', body_text)
        time_selectors = [
            'time',
            '.date',
            '.detail__date',
            '.read__time',
            '[class*="date"]',
            'meta[property="article:published_time"]'
        ]
        
        publication_time = "Time not found"
        for selector in time_selectors:
            time_element = soup.select_one(selector)
            if time_element:
                if time_element.name == 'meta':
                    publication_time = time_element.get('content', 'Time not found')
                else:
                    publication_time = time_element.get_text(strip=True) or 'Time not found'
                if publication_time != 'Time not found':
                    break
        
        return {
            'body_text': body_text,
            'publication_time': publication_time
        }
        
    except Exception as e:
        print(f"Error fetching full article content from {article_url}: {e}")
        return {
            'body_text': f"Error fetching content: {str(e)}",
            'publication_time': "Time not found"
        }


def scrape_detik_search(query, max_pages=3):
    all_articles = []
    
    print(f"Starting search for: '{query}'")
    print(f"Max pages to scrape: {max_pages}")
    print("-" * 50)
    
    for page in range(1, max_pages + 1):
        print(f"\n[PAGE {page}]")
        print("-" * 30)
        response = get_search_results(query, page)
        
        if not response:
            print(f"Failed to fetch page {page}. Skipping...")
            continue
            
        articles = parse_search_results(response.text)
        
        if not articles:
            print(f"No articles found on page {page}. Stopping pagination.")
            break
            
        print(f"Found {len(articles)} articles on page {page}")
        
        for i, article in enumerate(articles, 1):
            print(f"  Processing article {i}/{len(articles)}: {article['title'][:50]}...")            
            full_content = get_full_article_content(article['url'])            
            article.update(full_content)
            all_articles.append(article)
            time.sleep(0.5)

        if page < max_pages:
            time.sleep(1)
    
    return all_articles


def display_results(articles):
    if not articles:
        print("No articles found.")
        return
    
    print(f"\n{'='*80}")
    print(f"SEARCH RESULTS: {len(articles)} articles found")
    print(f"{'='*80}")
    
    for i, article in enumerate(articles, 1):
        print(f"\n[{i}] {article['title']}")
        print(f"    URL: {article['url']}")
        print(f"    Image: {article['image_link']}")
        print(f"    Published: {article['publication_time']}")
        print(f"    Content: {article['body_text']}")
        print("-" * 80)


def main():
    """
    Main function to run the scraper.
    """
    parser = argparse.ArgumentParser(description="Scrape news articles from detik.com")
    parser.add_argument("query", help="Search query")
    parser.add_argument("--pages", type=int, default=3, help="Number of pages to scrape (max 3)")
    
    args = parser.parse_args()
    
    max_pages = min(args.pages, 3)  # Cap at 3 pages
    
    try:
        articles = scrape_detik_search(args.query, max_pages)
        display_results(articles)
        if articles:
            filename = f"detik_search_{args.query.replace(' ', '_')}.txt"
            with open(filename, 'w', encoding='utf-8') as f:
                f.write(f"Detik.com Search Results for: {args.query}\n")
                f.write(f"Total articles: {len(articles)}\n")
                f.write("="*80 + "\n\n")
                
                for i, article in enumerate(articles, 1):
                    f.write(f"[{i}] {article['title']}\n")
                    f.write(f"URL: {article['url']}\n")
                    f.write(f"Image: {article['image_link']}\n")
                    f.write(f"Published: {article['publication_time']}\n")
                    f.write(f"Content: {article['body_text']}\n")
                    f.write("-" * 80 + "\n\n")
            
            print(f"\nResults also saved to: {filename}")
            
    except KeyboardInterrupt:
        print("\n\nScraping interrupted by user.")
        sys.exit(1)
    except Exception as e:
        print(f"\nAn unexpected error occurred: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
