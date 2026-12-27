# -*- coding: utf-8 -*-
"""The spine: the order a beginner should meet the sheet's skills in, and why each stage sits there.
The sheet is the source of what is covered; this order is the site's own writing."""

SPINE = [
 dict(n=1, name="How the web actually works",
   why="Everything later is a page and a request. Without this, every error after week four is a mystery instead of a message.",
   covers=["Programming Languages", "Frontend Technologies", "Networking & Infrastructure", "Project Management"],
   weeks="1-4"),
 dict(n=2, name="The language and the data",
   why="You cannot design a system you cannot model. Data outlives every framework you will learn this year.",
   covers=["SQL Databases", "NoSQL Databases", "ORM & Database Tools", "API Development"],
   weeks="5-8"),
 dict(n=3, name="The server",
   why="The day it is on the internet with real accounts is the day the constraints stop being theory.",
   covers=["Backend Frameworks & Runtime", "Authentication & Security", "Cloud Platforms"],
   weeks="9-13"),
 dict(n=4, name="The product",
   why="This is the part a hiring manager can see and use, and the part where being wrong costs someone money.",
   covers=["Testing & Quality", "E-Commerce Development", "Search Technologies", "Product Analytics & Marketing"],
   weeks="14-17"),
 dict(n=5, name="Scale, ops and the boring parts",
   why="After it works, the job is keeping it working at ten times the traffic and at three in the morning.",
   covers=["DevOps", "Monitoring & Observability", "Streaming & Messaging", "Real-Time Systems", "System Design"],
   weeks="18-22"),
 dict(n=6, name="The system and the job",
   why="This is the language of interviews and of your next five years. It turns the work into a hire.",
   covers=["Architecture Patterns", "Enterprise Platforms", "BPM & Workflow Tools", "Data Engineering", "AI & Machine Learning", "AI Automation", "Forecasting & Predictive Models", "Python Libraries", "SEO & Analytics"],
   weeks="23-26"),
]
