"""
Prompt Management System

Provides centralized prompt handling with templates,
variable substitution, and scene-based prompting.
"""

import os
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any
from pathlib import Path


@dataclass
class PromptTemplate:
    """Prompt template with variables."""
    name: str
    template: str
    variables: Dict[str, str] = field(default_factory=dict)
    description: Optional[str] = None
    
    def render(self, **kwargs) -> str:
        """Render template with variables."""
        vars_copy = {**self.variables, **kwargs}
        result = self.template
        for name, value in vars_copy.items():
            result = result.replace(f"{{{name}}}", str(value))
        return result
    
    def __str__(self) -> str:
        return f"PromptTemplate({self.name})"


# Built-in templates
BUILTIN_TEMPLATES = {
    "intro": PromptTemplate(
        name="intro",
        template="Create an intro scene for a {video_type} video titled {title}. Style: {style}",
        variables={"video_type": "chat", "style": "modern"},
        description="Video intro"
    ),
    "outro": PromptTemplate(
        name="outro",
        template="Create an outro screen with text: {cta}. Subscribe button.",
        variables={"cta": "Like and subscribe!"},
        description="Video outro"
    ),
    "caption": PromptTemplate(
        name="caption",
        template="{text}",
        description="Caption text"
    ),
    "scene_description": PromptTemplate(
        name="scene_description",
        template="Scene {scene_num}: {description}. {visual_notes}. Style: {style}",
        variables={"style": "cinematic"},
        description="Scene description for video"
    ),
}


class PromptManager:
    """Manage and load prompts from files."""
    
    def __init__(self, prompts_dir: Optional[str] = None):
        self.prompts_dir = prompts_dir
        self.templates: Dict[str, PromptTemplate] = {}
        self._load_builtins()
    
    def _load_builtins(self):
        """Load built-in templates."""
        for name, template in BUILTIN_TEMPLATES.items():
            self.templates[name] = template
    
    def load_from_file(self, filepath: str) -> Dict[str, PromptTemplate]:
        """Load templates from YAML/JSON file."""
        # Placeholder - implement as needed
        return {}
    
    def register(self, template: PromptTemplate):
        """Register a template."""
        self.templates[template.name] = template
    
    def get(self, name: str) -> Optional[PromptTemplate]:
        """Get template by name."""
        return self.templates.get(name)
    
    def render(self, name: str, **kwargs) -> str:
        """Render template by name."""
        template = self.get(name)
        if not template:
            raise ValueError(f"Template '{name}' not found")
        return template.render(**kwargs)
    
    def list_templates(self) -> List[str]:
        """List available templates."""
        return list(self.templates.keys())


# Global manager instance
_manager = None

def get_prompt_manager() -> PromptManager:
    """Get global prompt manager."""
    global _manager
    if _manager is None:
        _manager = PromptManager()
    return _manager


def render_template(template_name: str, **kwargs) -> str:
    """Quick template rendering."""
    return get_prompt_manager().render(template_name, **kwargs)


# Helper functions

def enhance_prompt(prompt: str, style: str = "natural") -> str:
    """Enhance a prompt for better generations."""
    styles = {
        "natural": "photorealistic, natural lighting, high detail",
        "artistic": "artistic painting, creative, expressive",
        "cinematic": "cinematic lighting, movie quality, dramatic",
        "cartoon": "cartoon style, vibrant colors, animated",
    }
    
    style_enhancement = styles.get(style.lower(), "")
    if style_enhancement and style_enhancement not in prompt.lower():
        prompt = f"{prompt}. {style_enhancement}"
    
    return prompt


def extract_variables(prompt: str) -> List[str]:
    """Extract {variable} placeholders from prompt."""
    pattern = r"\{(\w+)\}"
    return re.findall(pattern, prompt)


def substitute_variables(prompt: str, values: Dict[str, Any]) -> str:
    """Substitute all variables at once."""
    for key, value in values.items():
        prompt = prompt.replace(f"{{{key}}}", str(value))
    return prompt


# Scene-based prompting

def build_scene_prompt(scene_num: int, description: str, 
                     visual_style: str = "modern",
                     include_speaker: bool = True) -> str:
    """Build a full scene prompt for video generation."""
    template = get_prompt_manager().render(
        "scene_description",
        scene_num=scene_num,
        description=description,
        visual_notes=get_visual_notes(visual_style),
        style=visual_style
    )
    return template


def get_visual_notes(style: str = "modern") -> str:
    """Get visual style notes for a given style."""
    notes = {
        "modern": "clean background, bright lighting, crisp text",
        "dark": "dark background, neon accents, moody lighting",
        "vintage": "retro aesthetic, warm tones, nostalgic feel",
        "minimal": "plain background, focus on speaker"
    }
    return notes.get(style.lower(), notes["modern"])