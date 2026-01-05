#!/usr/bin/env python3
import sqlite3
import html
import json
import os
from pathlib import Path

class SQLStoryGenerator:
    def __init__(self):
        self.base = Path(__file__).parent
        self.db_path = self.base / "bookstore.db"
        self.out_dir = self.base / "docs"
        self.templates = self.base / "templates"
        
        # RESET THE WORLD: Delete the DB to start fresh every time we generate
        if self.db_path.exists():
            os.remove(self.db_path)
        
        self.conn = sqlite3.connect(str(self.db_path))

    def render_result(self, cursor, affected_table=None):
        """Robust renderer for SELECT results or Action confirmations"""
        if cursor.description:
            # It is a SELECT query
            headers = [d[0] for d in cursor.description]
            rows = cursor.fetchall()
            
            if not rows: 
                return "<div style='padding:20px; color:#666;'><em>Query ran successfully, but found no matching rows.</em></div>"
            
            out = "<table><thead><tr>"
            for h in headers: out += f"<th>{h}</th>"
            out += "</tr></thead><tbody>"
            for row in rows:
                out += "<tr>"
                for cell in row: 
                    val = str(cell) if cell is not None else "NULL"
                    style = "color:#ccc; font-style:italic;" if val == "NULL" else ""
                    out += f"<td style='{style}'>{html.escape(val)}</td>"
                out += "</tr>"
            out += "</tbody></table>"
            return out
        else:
            # It is an Action query (CREATE, INSERT, UPDATE)
            # We want to show the user the table AFTER their action
            msg = "<div style='padding:15px; color:#2e7d32; background:#e8f5e9;'><strong>✓ Command Executed Successfully</strong></div>"
            
            if affected_table:
                try:
                    c2 = self.conn.cursor()
                    c2.execute(f"SELECT * FROM {affected_table}")
                    msg += "<div style='padding:10px; background:#f8f9fa; border-top:1px solid #eee;'><strong>Current Table State:</strong></div>"
                    msg += self.render_result(c2)
                except:
                    pass # Table might not exist yet or error
            return msg

    def guess_table(self, sql):
        """Helper to figure out what table to show after an update"""
        u_sql = sql.upper()
        tokens = u_sql.split()
        keywords = ["INTO", "UPDATE", "FROM", "TABLE"]
        for k in keywords:
            if k in tokens:
                try: 
                    # Get word right after keyword
                    return tokens[tokens.index(k) + 1]
                except: 
                    pass
        return None

    def generate(self):
        print("Generating SQL Master Course...")
        
        # 1. Gather all examples
        examples_flat = []
        topics = sorted([d for d in (self.base / "examples").iterdir() if d.is_dir()])
        
        for topic in topics:
            meta = json.loads((topic / "topic.json").read_text())
            exs = sorted([d for d in topic.iterdir() if d.is_dir()])
            for ex in exs:
                examples_flat.append({
                    "topic_id": topic.name,
                    "topic_title": meta["title"],
                    "path": ex,
                    "name": ex.name,
                    "context": meta.get("context_hook", "Continuing our database journey...")
                })

        # 2. Execute in order
        cursor = self.conn.cursor()
        results = []
        
        for item in examples_flat:
            print(f"  Running: {item['name']}")
            sql = (item['path'] / "query.sql").read_text()
            desc = (item['path'] / "description.html").read_text()
            
            try:
                # Handle scripts vs single commands
                if ";" in sql and sql.count(";") > 1:
                    self.conn.executescript(sql)
                    # For scripts, we just show success, hard to guess table
                    out_html = "<div style='padding:20px;'><em>Script executed successfully.</em></div>"
                else:
                    cursor.execute(sql)
                    out_html = self.render_result(cursor, self.guess_table(sql))
                self.conn.commit()
            except sqlite3.Error as e:
                out_html = f"<div style='padding:20px; background:#ffebee; color:#c62828;'><strong>SQL Error:</strong> {e}</div>"

            results.append({
                **item,
                "title": item['name'].replace("_", " ").title(),
                "desc": desc,
                "sql": sql,
                "result": out_html
            })

        # 3. Generate HTML
        with open(self.templates / "header.html") as f: head_tmpl = f.read()
        with open(self.templates / "footer.html") as f: foot_tmpl = f.read()
        with open(self.templates / "example.html") as f: ex_tmpl = f.read()

        # Build Navigation
        nav_links = '<a href="index.html" class="home">Course Index</a>'
        unique_topics = sorted(list(set((r['topic_id'], r['topic_title']) for r in results)))
        
        for tid, ttitle in unique_topics:
            nav_links += f'<a href="{tid}.html">{ttitle}</a>'

        # Generate Topic Pages
        for tid, ttitle in unique_topics:
            topic_items = [r for r in results if r['topic_id'] == tid]
            
            # Fill Header
            content = head_tmpl.replace("{TITLE}", ttitle).replace("{NAV_LINKS}", nav_links)
            content += f'<div class="example"><h2>Topic Overview</h2><p>Examples in this section:</p><ul>'
            for item in topic_items:
                content += f"<li>{item['title']}</li>"
            content += "</ul></div>"

            # Fill Examples
            for item in topic_items:
                blk = ex_tmpl.replace("{EXAMPLE_NAME}", item['title'])
                blk = blk.replace("{DESCRIPTION}", item['desc'])
                blk = blk.replace("{CONTEXT}", item['context'])
                blk = blk.replace("{QUERY_SQL}", html.escape(item['sql']))
                blk = blk.replace("{RESULT_HTML}", item['result'])
                content += blk
            
            content += foot_tmpl
            (self.out_dir / f"{tid}.html").write_text(content)

        # Generate Index
        idx = head_tmpl.replace("{TITLE}", "Home").replace("{NAV_LINKS}", nav_links)
        idx += """
        <div class="example">
            <h2>Welcome to the SQL Master Course</h2>
            <div class="description">
                <p>This is a <strong>Continuous State</strong> learning system. Unlike other tutorials where every example resets, 
                here we build a single database (a Bookstore) from start to finish.</p>

                <div style="margin-top: 20px; padding-top: 20px; border-top: 1px solid #eee;">
                    <a href="https://github.com/buckrogers1965/sqlite3_learning" target="_blank" style="display:inline-block; background:#24292e; color:white; padding:10px 15px; border-radius:5px; text-decoration:none; font-weight:bold;"> View Source on GitHub </a> </div>
                
                <p><strong>The Journey:</strong></p>
                <ol>
                    <li><strong>Structure:</strong> We define what a "Book" and a "Customer" look like.</li>
                    <li><strong>Data:</strong> We fill the shelves with inventory.</li>
                    <li><strong>Queries:</strong> We search for specific books.</li>
                    <li><strong>Transactions:</strong> We process sales (Updates/Deletes).</li>
                    <li><strong>Analytics:</strong> We use Math (Aggregates) to see how much money we made.</li>
                </ol>
            </div>
            <h3>Start Here:</h3>
        """
        for tid, ttitle in unique_topics:
             idx += f'<div style="margin:10px 0; padding:15px; background:#f8f9fa; border:1px solid #eee; border-radius:4px;"><a href="{tid}.html" style="font-size:1.2em; font-weight:bold; color:#2c3e50; text-decoration:none;">{ttitle}</a></div>'
        
        idx += "</div>" + foot_tmpl
        (self.out_dir / "index.html").write_text(idx)

        print("Done! Open html_output/index.html")

if __name__ == "__main__":
    SQLStoryGenerator().generate()
