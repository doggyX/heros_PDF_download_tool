from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.firefox.service import Service
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.firefox import GeckoDriverManager
import requests
import time
import re
import os
import urllib.parse

# ===================== 配置 =====================
TARGET_URL = "https://dcon26.mapyourshow.com/8_0/explore/session-tracks.cfm/#/show/cat-sessiontracks|07.%20Optimizing%20High-Speed%20Link%20Design"
SAVE_FOLDER = "./downloaded_pdfs/"
WAIT_TIMEOUT = 10
# ================================================

def init_firefox():
    options = webdriver.FirefoxOptions()
    # 不无头，让你看得见、能登录
    driver = webdriver.Firefox(
        service=Service(GeckoDriverManager().install()),
        options=options
    )
    driver.maximize_window()
    return driver

def get_pdf_url(driver, a_elem):
    """获取 PDF 链接（模仿右键"从链接另存文件为"）"""
    pdf_url = a_elem.get_attribute("href")
    return pdf_url

def download_pdf(pdf_url, save_path, driver):
    try:
        cookies = {c["name"]: c["value"] for c in driver.get_cookies()}
        headers = {
            "User-Agent": driver.execute_script("return navigator.userAgent;"),
            "Referer": TARGET_URL
        }
        r = requests.get(pdf_url, cookies=cookies, headers=headers, stream=True, timeout=30)
        if r.status_code == 200:
            with open(save_path, "wb") as f:
                for chunk in r.iter_content(8192):
                    f.write(chunk)
            print(f"✅ 下载成功：{save_path}")
            return True
        else:
            print(f"❌ 下载失败，状态码：{r.status_code}")
            return False
    except Exception as e:
        print(f"❌ 下载异常：{e}")
        return False

def process_url(driver, target_url, save_folder):
    """处理单个链接"""
    try:
        driver.get(target_url)
        print("开始抓取...\n")
        
        # 等待页面完全加载
        time.sleep(5)
        
        # 滚动页面以加载所有动态内容
        print("正在滚动页面加载所有内容...")
        
        # 实现平滑滚动，模拟真实用户行为
        def smooth_scroll_to(driver, position):
            driver.execute_script(f"window.scrollTo({{top: {position}, behavior: 'smooth'}});")
        
        # 多次滚动，确保所有内容加载
        scroll_count = 0
        max_scrolls = 5
        previous_height = 0
        
        while scroll_count < max_scrolls:
            # 滚动到底部
            smooth_scroll_to(driver, "document.body.scrollHeight")
            time.sleep(4)  # 等待更长时间
            
            # 检查页面高度是否增加
            current_height = driver.execute_script("return document.body.scrollHeight")
            if current_height == previous_height:
                print("页面高度不再增加，停止滚动")
                break
            
            previous_height = current_height
            scroll_count += 1
            print(f"滚动第 {scroll_count} 次")
            
            # 滚动到顶部
            smooth_scroll_to(driver, 0)
            time.sleep(2)
        
        # 最后再滚动到底部，确保所有内容可见
        smooth_scroll_to(driver, "document.body.scrollHeight")
        time.sleep(5)

        # 第一层：所有 a.bb-0.color-inherit
        first_links = WebDriverWait(driver, WAIT_TIMEOUT).until(
            EC.presence_of_all_elements_located((By.CSS_SELECTOR, "a.bb-0.color-inherit"))
        )
        print(f"找到 {len(first_links)} 个一级链接")

        for x, a1 in enumerate(first_links, 1):
            try:
                url1 = a1.get_attribute("href")
                title1 = a1.text.strip()
                print(f"\n===== 第 {x} 个会议：{title1} =====")

                # 新标签打开
                driver.execute_script(f"window.open('{url1}')")
                driver.switch_to.window(driver.window_handles[-1])
                time.sleep(2)

                # 找 Handouts
                try:
                    handout_h2 = WebDriverWait(driver, WAIT_TIMEOUT).until(
                        EC.presence_of_element_located(
                            (By.XPATH, '//h2[@class="section-heading" and text()="Handouts"]')
                        )
                    )
                    handout_div = handout_h2.find_element(By.XPATH, "./following-sibling::div[1]")
                    a2_list = handout_div.find_elements(By.XPATH, ".//a")
                except:
                    print(f"第{x}个：无 Handouts，跳过")
                    driver.close()
                    driver.switch_to.window(driver.window_handles[0])
                    continue

                # 遍历每个附件
                for y, a2 in enumerate(a2_list, 1):
                    try:
                        text = a2.text.strip()
                        clean = re.sub(r'[\\/*?:"<>|]', '_', text)[:60]
                        print(f"  {x}-{y}：{clean}")

                        pdf_url = get_pdf_url(driver, a2)
                        if not pdf_url:
                            print(f"  {x}-{y}：未获取到PDF链接")
                            continue

                        filename = f"{x}-{y}-{clean}.pdf"
                        save_path = os.path.join(save_folder, filename)
                        download_pdf(pdf_url, save_path, driver)

                    except Exception as e:
                        print(f"  {x}-{y} 失败：{e}")
                        continue

                driver.close()
                driver.switch_to.window(driver.window_handles[0])

            except Exception as e:
                print(f"第{x}个会议处理失败：{e}")
                if len(driver.window_handles) > 1:
                    driver.close()
                    driver.switch_to.window(driver.window_handles[0])
                continue

        print("\n" + "="*60)
        print("当前链接处理完成！文件保存在：" + os.path.abspath(save_folder))

    except Exception as e:
        print(f"处理出错：{e}")

def main():
    driver = init_firefox()
    os.makedirs(SAVE_FOLDER, exist_ok=True)

    try:
        # 首次登录
        driver.get(TARGET_URL)
        print("=" * 60)
        print("请在 Firefox 里登录，登录完回到这里按 Enter 继续")
        input("按 Enter 开始抓取 >>> ")
        
        # 处理第一个链接
        process_url(driver, TARGET_URL, SAVE_FOLDER)
        
        # 循环处理后续链接
        while True:
            print("\n" + "="*60)
            print("输入下一个链接（或输入 'exit' 退出）：")
            next_url = input("链接：").strip()
            
            if next_url.lower() == 'exit':
                print("退出程序...")
                break
            
            if not next_url:
                print("链接不能为空，请重新输入")
                continue
            
            print(f"\n开始处理新链接：{next_url}")
            process_url(driver, next_url, SAVE_FOLDER)

    except Exception as e:
        print(f"整体出错：{e}")
    finally:
        driver.quit()

if __name__ == "__main__":
    main()
