from typing import Literal

from pydantic import BaseModel, Field


class OtpRequestIn(BaseModel):
    phone: str = Field(min_length=6, max_length=32)


class OtpRequestOut(BaseModel):
    sent: bool
    sms_provider: str
    expires_in_seconds: int = 300
    message: str
    dev_otp: str | None = None


class UserLoginIn(BaseModel):
    name: str = Field(default="", max_length=120)
    phone: str = Field(min_length=6, max_length=32)
    otp: str = Field(min_length=4, max_length=8)
    language: str = "en"


class AdminLoginIn(BaseModel):
    admin_id: str = Field(min_length=2, max_length=64)
    passcode: str = Field(min_length=4, max_length=64)
    robot_id: str = Field(min_length=2, max_length=64)
    app_id: str = Field(min_length=2, max_length=64)


class AuthSessionOut(BaseModel):
    access_token: str
    role: Literal["user", "admin"]
    display_name: str
    robot_id: str | None = None
    app_id: str | None = None
    robot_connected: bool = False
    setup_done: bool = False
    configured_plot_id: str | None = None


class UserSetupIn(BaseModel):
    plot_id: str = Field(min_length=2, max_length=64)
    robot_id: str = Field(min_length=2, max_length=64)


class RobotConnectIn(BaseModel):
    robot_id: str = Field(min_length=2, max_length=64)
    app_id: str = Field(min_length=2, max_length=64)
    plot_id: str = "PLOT-001"
