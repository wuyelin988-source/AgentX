"""
Agent X - Self-Improvement Routes
Exposes Skill Smither, Sub-Agent, and Learning Loop stats to the frontend.
"""

import json
from fastapi import APIRouter
from pathlib import Path
from typing import Any
from pydantic import BaseModel

router = APIRouter(prefix="/api/self-improvement", tags=["self-improvement"])


# ============================================================
# Skill Smither
# ============================================================

@router.get("/skill-smither/stats")
async def get_skill_smither_stats():
    """Get Skill Smither stats and list of auto-generated skills."""
    try:
        from services.skill_smither import SkillSmither
        smither = SkillSmither()
        stats = smither.get_stats()
        return {"status": "ok", "stats": stats}
    except ImportError:
        return {"status": "disabled", "error": "Skill Smither not installed"}
    except Exception as e:
        return {"status": "error", "error": str(e)}


@router.get("/skill-smither/list")
async def list_auto_skills():
    """List all auto-generated skills."""
    try:
        from services.skill_loader import skill_loader
        auto_skills = [
            s for s in skill_loader.list_skills()
            if s.get("name", "").startswith("auto_")
        ]
        return {"status": "ok", "skills": auto_skills, "count": len(auto_skills)}
    except ImportError:
        return {"status": "disabled", "error": "Skill Smither not installed"}
    except Exception as e:
        return {"status": "error", "error": str(e)}


# ============================================================
# Sub-Agent
# ============================================================

class SubAgentDecomposeRequest(BaseModel):
    task: str


@router.post("/sub-agent/decompose")
async def decompose_task(body: SubAgentDecomposeRequest):
    """Decompose a complex task into parallel sub-tasks."""
    try:
        from services.sub_agent import TaskDecomposer
        sub_tasks = TaskDecomposer.decompose(body.task)
        return {
            "status": "ok",
            "task": body.task,
            "sub_tasks": [
                {
                    "name": s.name,
                    "task": s.task[:100],
                    "tools": s.tools,
                    "timeout": s.timeout,
                }
                for s in sub_tasks
            ],
            "count": len(sub_tasks),
        }
    except ImportError:
        return {"status": "disabled", "error": "Sub-Agent not installed"}
    except Exception as e:
        return {"status": "error", "error": str(e)}


# ============================================================
# Learning Loop
# ============================================================

@router.get("/learning-loop/stats")
async def get_learning_loop_stats():
    """Get Learning Loop stats and improvement suggestions."""
    try:
        from services.learning_loop import get_learning_loop
        ll = get_learning_loop()
        stats = ll.get_stats()
        suggestions = ll.get_improvement_suggestions()
        strategies = ll.get_learned_strategies()
        return {
            "status": "ok",
            "stats": stats,
            "suggestions": suggestions,
            "strategies": strategies,
        }
    except ImportError:
        return {"status": "disabled", "error": "Learning Loop not installed"}
    except Exception as e:
        return {"status": "error", "error": str(e)}
